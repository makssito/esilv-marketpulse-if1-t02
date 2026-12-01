"""Disk-backed Parquet cache with atomic writes (.tmp -> rename) and CachedPriceSource."""

from __future__ import annotations

import logging
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from market_monitor.data.schema import SourceError
from market_monitor.data.source import PriceSource

log = logging.getLogger(__name__)

# Tolerance for market weekends / holidays when verifying cached date coverage.
_CALENDAR_TOLERANCE = timedelta(days=4)


class ParquetCache:
    """Stores per-ticker price DataFrames as compressed Parquet files."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir

    def _path_for(self, ticker: str) -> Path:
        safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in ticker)
        return self.cache_dir / f"{safe_name}.parquet"

    def save(self, ticker: str, df: pd.DataFrame) -> Path:
        """Atomically write DataFrame to Parquet via a .tmp file."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        target = self._path_for(ticker)
        tmp_path = target.with_suffix(".parquet.tmp")
        df.to_parquet(tmp_path)
        tmp_path.replace(target)
        log.debug("Cached %d rows for %s at %s", len(df), ticker, target)
        return target

    def load(self, ticker: str) -> pd.DataFrame | None:
        """Load cached DataFrame if present, else return None."""
        target = self._path_for(ticker)
        if not target.exists():
            return None
        df = pd.read_parquet(target)
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        return df.sort_index()

    def last_updated(self, ticker: str) -> datetime | None:
        """Return UTC modification timestamp of the cache file, or None if absent."""
        target = self._path_for(ticker)
        if not target.exists():
            return None
        return datetime.fromtimestamp(target.stat().st_mtime, tz=UTC)

    def is_fresh(self, ticker: str, ttl_seconds: float) -> bool:
        """Return True when the cached file exists and is younger than `ttl_seconds`."""
        target = self._path_for(ticker)
        if not target.exists():
            return False
        age = time.time() - target.stat().st_mtime
        return age <= ttl_seconds


def _slice_by_dates(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Return rows whose index falls within [start, end] inclusive."""
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    return df.loc[(df.index >= start_ts) & (df.index <= end_ts)]


def _covers_range(df: pd.DataFrame, start: date, end: date) -> bool:
    """Return True if the cached DataFrame covers [start, end] within holiday tolerance."""
    if df.empty:
        return False
    first = df.index.min().date()
    last = df.index.max().date()
    return first <= (start + _CALENDAR_TOLERANCE) and last >= (end - _CALENDAR_TOLERANCE)


class CachedPriceSource:
    """PriceSource decorator combining disk Parquet caching and graceful degradation.

    - Serves fresh cached data directly without hitting the upstream provider.
    - On upstream SourceError, logs a warning and degrades to cached data if available.
    """

    def __init__(
        self,
        source: PriceSource,
        cache: ParquetCache,
        ttl_seconds: float = 3600.0,
    ) -> None:
        self.source = source
        self.cache = cache
        self.ttl_seconds = ttl_seconds

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Return historical OHLCV data, using ParquetCache when fresh or on upstream failure."""
        cached = self.cache.load(ticker)

        if (
            cached is not None
            and self.cache.is_fresh(ticker, self.ttl_seconds)
            and _covers_range(cached, start, end)
        ):
            sliced = _slice_by_dates(cached, start, end)
            if not sliced.empty:
                log.debug("Cache hit for %s (%s..%s): %d rows", ticker, start, end, len(sliced))
                return sliced

        try:
            fresh = self.source.history(ticker, start, end)
        except SourceError as exc:
            if cached is not None and not cached.empty:
                log.warning(
                    "Fetch failed for %s (%s) — degrading gracefully to cached data",
                    ticker,
                    exc,
                )
                fallback_slice = _slice_by_dates(cached, start, end)
                return fallback_slice if not fallback_slice.empty else cached
            raise

        merged = self._merge_with_cache(cached, fresh)
        self.cache.save(ticker, merged)
        return _slice_by_dates(merged, start, end)

    @staticmethod
    def _merge_with_cache(cached: pd.DataFrame | None, fresh: pd.DataFrame) -> pd.DataFrame:
        if cached is None or cached.empty:
            return fresh
        combined = pd.concat([cached, fresh])
        return combined[~combined.index.duplicated(keep="last")].sort_index()
