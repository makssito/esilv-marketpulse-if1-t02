"""Data contracts, validation, and domain models for market data."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

PRICE_COLUMNS: tuple[str, ...] = ("open", "high", "low", "close", "volume")


class SourceError(RuntimeError):
    """Raised when a market data source fails to fetch or validate data."""


@dataclass(frozen=True)
class Instrument:
    """Immutable descriptor of a tracked financial instrument."""

    ticker: str
    bloomberg_ticker: str
    name: str
    asset_class: str = "Equity"
    currency: str = "USD"


DEFAULT_INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument(ticker="NVDA", bloomberg_ticker="NVDA US Equity", name="NVIDIA Corp."),
    Instrument(ticker="TSLA", bloomberg_ticker="TSLA US Equity", name="Tesla Inc."),
)


def normalize_price_frame(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Validate and normalize a raw OHLCV DataFrame into the canonical contract.

    Canonical contract:
    - Sorted, deduplicated, timezone-naive DatetimeIndex named "date".
    - Exact lowercase columns: ("open", "high", "low", "close", "volume").
    - Numeric float64 values with no missing "close" rows.
    """
    if df is None or df.empty:
        raise SourceError(f"Empty price dataset returned for {ticker}")

    frame = df.copy()

    # yfinance >= 0.2.50 can return a MultiIndex on columns, e.g. ("Close", "NVDA").
    if isinstance(frame.columns, pd.MultiIndex):
        frame.columns = [str(col[0]).strip().lower() for col in frame.columns]
    else:
        frame.columns = [str(col).strip().lower() for col in frame.columns]

    missing = [col for col in PRICE_COLUMNS if col not in frame.columns]
    if missing:
        raise SourceError(f"Missing required columns {missing} for {ticker}")

    frame = frame.loc[:, list(PRICE_COLUMNS)]

    if not isinstance(frame.index, pd.DatetimeIndex):
        try:
            frame.index = pd.to_datetime(frame.index)
        except (TypeError, ValueError) as exc:
            raise SourceError(f"Invalid date index for {ticker}: {exc}") from exc

    if frame.index.tz is not None:
        frame.index = frame.index.tz_convert("UTC").tz_localize(None)

    frame.index.name = "date"
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()

    for col in PRICE_COLUMNS:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")

    frame = frame.dropna(subset=["close"])
    if frame.empty:
        raise SourceError(f"No valid closing prices remaining for {ticker}")

    return frame
