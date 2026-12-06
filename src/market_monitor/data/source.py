"""Unified PriceSource protocol with Bloomberg and Fallback implementations."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date, timedelta
from typing import Protocol

import pandas as pd
import requests
import yfinance as yf
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from market_monitor.data.schema import SourceError, normalize_price_frame

log = logging.getLogger(__name__)

TRANSIENT_ERRORS = (requests.RequestException, TimeoutError, ConnectionError, OSError)

DownloaderFn = Callable[[str, date, date], pd.DataFrame]


class PriceSource(Protocol):
    """Contract implemented by all market data providers."""

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Return historical OHLCV data indexed by DatetimeIndex (naive daily dates)."""
        ...


class BloombergSource:
    """Bloomberg BLPAPI price source (skeleton — to be implemented in PR 1B)."""

    def __init__(self, host: str = "localhost", port: int = 8194) -> None:
        self.host = host
        self.port = port

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Fetch historical PX_LAST / OHLCV via blpapi HistoricalDataRequest."""
        raise NotImplementedError("BloombergSource.history will be implemented in Phase 1 (PR 1B).")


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
