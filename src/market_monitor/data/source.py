"""Unified PriceSource protocol with Bloomberg and Fallback implementations."""

from __future__ import annotations

import importlib
import logging
import time
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any, Protocol

import pandas as pd
import requests
import yfinance as yf
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from market_monitor.data.schema import DEFAULT_INSTRUMENTS, SourceError, normalize_price_frame

log = logging.getLogger(__name__)

TRANSIENT_ERRORS = (requests.RequestException, TimeoutError, ConnectionError, OSError)

DownloaderFn = Callable[[str, date, date], pd.DataFrame]

BLOOMBERG_REFDATA_SERVICE = "//blp/refdata"
BLOOMBERG_OHLCV_FIELDS: dict[str, str] = {
    "PX_OPEN": "open",
    "PX_HIGH": "high",
    "PX_LOW": "low",
    "PX_LAST": "close",
    "PX_VOLUME": "volume",
}
_TICKER_TO_BLOOMBERG: dict[str, str] = {
    inst.ticker.upper(): inst.bloomberg_ticker for inst in DEFAULT_INSTRUMENTS
}


class PriceSource(Protocol):
    """Contract implemented by all market data providers."""

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Return historical OHLCV data indexed by DatetimeIndex (naive daily dates)."""
        ...


def resolve_bloomberg_security(ticker: str) -> str:
    """Map a short ticker (e.g. 'NVDA') to its Bloomberg security string ('NVDA US Equity').

    Already-qualified Bloomberg security strings containing whitespace are returned as-is.
    """
    cleaned = ticker.strip()
    if not cleaned:
        raise SourceError("Ticker must be a non-empty string")
    if " " in cleaned:
        return cleaned
    return _TICKER_TO_BLOOMBERG.get(cleaned.upper(), f"{cleaned.upper()} US Equity")


def _import_blpapi() -> Any:
    """Lazily import blpapi so the codebase runs and tests cleanly without a Terminal."""
    try:
        return importlib.import_module("blpapi")
    except ImportError as exc:
        raise SourceError(
            "Bloomberg blpapi package is not installed; use DATA_SOURCE=fallback "
            "or install blpapi on a host with Bloomberg Desktop/Server API access."
        ) from exc


class BloombergSource:
    """Bloomberg BLPAPI price source implementing the PriceSource protocol.

    Follows the standard BLPAPI lifecycle:
    Session -> //blp/refdata -> HistoricalDataRequest -> sendRequest -> nextEvent loop.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 8194,
        timeout_ms: int = 10_000,
        blpapi_module: Any | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout_ms = timeout_ms
        self._blpapi = blpapi_module

    def _get_blpapi(self) -> Any:
        return self._blpapi if self._blpapi is not None else _import_blpapi()

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Fetch historical daily OHLCV bars via BLPAPI HistoricalDataRequest."""
        if start > end:
            raise SourceError(f"Invalid date range for {ticker}: {start} > {end}")

        security = resolve_bloomberg_security(ticker)
        blpapi = self._get_blpapi()

        opts = blpapi.SessionOptions()
        opts.setServerHost(self.host)
        opts.setServerPort(self.port)

        session = blpapi.Session(opts)
        if not session.start():
            raise SourceError(f"Failed to start Bloomberg session at {self.host}:{self.port}")

        try:
            if not session.openService(BLOOMBERG_REFDATA_SERVICE):
                raise SourceError(f"Failed to open Bloomberg service {BLOOMBERG_REFDATA_SERVICE}")

            svc = session.getService(BLOOMBERG_REFDATA_SERVICE)
            req = svc.createRequest("HistoricalDataRequest")
            req.append("securities", security)
            for bbg_field in BLOOMBERG_OHLCV_FIELDS:
                req.append("fields", bbg_field)
            req.set("startDate", start.strftime("%Y%m%d"))
            req.set("endDate", end.strftime("%Y%m%d"))
            req.set("periodicitySelection", "DAILY")

            session.sendRequest(req)
            rows = self._collect_rows(session, blpapi, security)
        except SourceError:
            raise
        except Exception as exc:
            log.warning("Bloomberg fetch failed for %s (%s..%s): %s", security, start, end, exc)
            raise SourceError(f"Bloomberg request failed for {security}: {exc}") from exc
        finally:
            session.stop()

        if not rows:
            raise SourceError(f"No historical bars returned by Bloomberg for {security}")

        raw_df = pd.DataFrame(rows).set_index("date")
        df = normalize_price_frame(raw_df, ticker=security)
        log.info("Fetched %d Bloomberg rows for %s (%s..%s)", len(df), security, start, end)
        return df

    def _collect_rows(self, session: Any, blpapi: Any, security: str) -> list[dict[str, Any]]:
        """Consume asynchronous PARTIAL_RESPONSE / RESPONSE chunks until completion."""
        rows: list[dict[str, Any]] = []
        partial_type = blpapi.Event.PARTIAL_RESPONSE
        response_type = blpapi.Event.RESPONSE
        timeout_type = blpapi.Event.TIMEOUT

        while True:
            event = session.nextEvent(self.timeout_ms)
            event_type = event.eventType()

            if event_type == timeout_type:
                raise SourceError(
                    f"Timed out after {self.timeout_ms}ms waiting for Bloomberg data ({security})"
                )

            if event_type in (partial_type, response_type):
                for msg in event:
                    if not msg.hasElement("securityData"):
                        continue
                    sec_data = msg.getElement("securityData")
                    if sec_data.hasElement("securityError"):
                        err = sec_data.getElement("securityError")
                        raise SourceError(f"Bloomberg securityError for {security}: {err}")
                    if not sec_data.hasElement("fieldData"):
                        continue
                    field_data = sec_data.getElement("fieldData")
                    for idx in range(field_data.numValues()):
                        bar = field_data.getValueAsElement(idx)
                        row: dict[str, Any] = {"date": bar.getElementAsDatetime("date")}
                        for bbg_field, col_name in BLOOMBERG_OHLCV_FIELDS.items():
                            row[col_name] = (
                                bar.getElementAsFloat(bbg_field)
                                if bar.hasElement(bbg_field)
                                else float("nan")
                            )
                        rows.append(row)

            if event_type == response_type:
                break

        return rows


def _default_yfinance_download(ticker: str, start: date, end: date) -> pd.DataFrame:
    """Download daily OHLCV bars from Yahoo Finance (end date inclusive)."""
    # yfinance treats `end` as exclusive, so add 1 day to make [start, end] inclusive.
    end_exclusive = end + timedelta(days=1)
    return yf.download(
        ticker,
        start=start.isoformat(),
        end=end_exclusive.isoformat(),
        interval="1d",
        auto_adjust=False,
        progress=False,
        threads=False,
        timeout=10,
    )


class FallbackSource:
    """Open-web fallback price source backed by yfinance with selective retries.

    Retries transient network/timeout errors with exponential backoff, but never
    retries permanent validation or missing-ticker errors (SourceError).
    """

    def __init__(
        self,
        downloader: DownloaderFn | None = None,
        max_attempts: int = 3,
        min_wait_seconds: float = 1.0,
        max_wait_seconds: float = 10.0,
        rate_limit_seconds: float = 0.0,
    ) -> None:
        self._downloader = downloader or _default_yfinance_download
        self._max_attempts = max_attempts
        self._min_wait_seconds = min_wait_seconds
        self._max_wait_seconds = max_wait_seconds
        self._rate_limit_seconds = rate_limit_seconds
        self._last_call_ts: float = 0.0

    def _respect_rate_limit(self) -> None:
        if self._rate_limit_seconds <= 0.0:
            return
        elapsed = time.monotonic() - self._last_call_ts
        remaining = self._rate_limit_seconds - elapsed
        if remaining > 0.0:
            time.sleep(remaining)
        self._last_call_ts = time.monotonic()

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Fetch and validate historical daily OHLCV bars for `ticker`."""
        if not ticker or not ticker.strip():
            raise SourceError("Ticker must be a non-empty string")
        if start > end:
            raise SourceError(f"Invalid date range for {ticker}: {start} > {end}")

        @retry(
            retry=retry_if_exception_type(TRANSIENT_ERRORS),
            stop=stop_after_attempt(self._max_attempts),
            wait=wait_exponential(min=self._min_wait_seconds, max=self._max_wait_seconds),
            reraise=True,
        )
        def _fetch() -> pd.DataFrame:
            self._respect_rate_limit()
            return self._downloader(ticker, start, end)

        try:
            raw = _fetch()
        except SourceError:
            raise
        except Exception as exc:
            log.warning("Fallback fetch failed for %s (%s..%s): %s", ticker, start, end, exc)
            raise SourceError(f"Failed to fetch {ticker} from fallback source: {exc}") from exc

        df = normalize_price_frame(raw, ticker=ticker)
        log.info("Fetched %d rows for %s (%s..%s)", len(df), ticker, start, end)
        return df
