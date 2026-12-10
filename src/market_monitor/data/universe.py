"""Multi-series (2 + 1) universe fetching and common-date alignment helpers."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta

import pandas as pd

from market_monitor.data.schema import (
    DEFAULT_INSTRUMENTS,
    DEFAULT_LOOKBACK_DAYS,
    Instrument,
    SourceError,
)
from market_monitor.data.source import PriceSource


def default_date_window(
    end: date | None = None,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> tuple[date, date]:
    """Return the default [start, end] date window (1 year by default)."""
    if lookback_days <= 0:
        raise ValueError("lookback_days must be strictly positive")
    end_date = end or date.today()
    start_date = end_date - timedelta(days=lookback_days)
    return start_date, end_date


def align_close_prices(frames_by_ticker: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """Align closing prices of multiple instruments on their common trading dates.

    Uses an inner join on the DatetimeIndex and drops rows containing any NaN so
    non-trading days, holidays, or missing dates are handled consistently across
    all series (2 instruments + 1 benchmark).
    """
    if not frames_by_ticker:
        raise SourceError("No price series provided for alignment")

    series_map: dict[str, pd.Series] = {}
    for ticker, df in frames_by_ticker.items():
        if df is None or df.empty or "close" not in df.columns:
            raise SourceError(f"Missing or empty 'close' series for {ticker}")
        close = pd.to_numeric(df["close"], errors="coerce").dropna()
        if close.empty:
            raise SourceError(f"No valid closing prices for {ticker}")
        series_map[ticker] = close

    aligned = pd.concat(series_map, axis=1, join="inner").dropna().sort_index()
    if aligned.empty:
        tickers = ", ".join(frames_by_ticker.keys())
        raise SourceError(f"No overlapping trading dates found across series: {tickers}")

    aligned.index.name = "date"
    return aligned


def fetch_universe(
    source: PriceSource,
    instruments: Iterable[Instrument] = DEFAULT_INSTRUMENTS,
    start: date | None = None,
    end: date | None = None,
) -> pd.DataFrame:
    """Fetch all instruments (default: NVDA, TSLA, ^GSPC) over a 1Y window and align closes."""
    default_start, default_end = default_date_window(end=end)
    start_date = start or default_start
    end_date = end or default_end

    frames: dict[str, pd.DataFrame] = {}
    for inst in instruments:
        frames[inst.ticker] = source.history(inst.ticker, start_date, end_date)

    return align_close_prices(frames)
