"""Unit tests for the data layer (schema validation, FallbackSource, ParquetCache)."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import requests

from market_monitor.data.cache import CachedPriceSource, ParquetCache
from market_monitor.data.schema import PRICE_COLUMNS, SourceError, normalize_price_frame
from market_monitor.data.source import FallbackSource


@pytest.fixture
def sample_ohlcv() -> pd.DataFrame:
    dates = pd.date_range("2026-01-05", periods=5, freq="B")
    return pd.DataFrame(
        {
            "Open": [130.0, 132.0, 131.5, 135.0, 136.0],
            "High": [133.0, 134.0, 135.5, 137.0, 139.0],
            "Low": [129.0, 130.5, 130.0, 134.0, 135.0],
            "Close": [132.0, 131.0, 135.0, 136.5, 138.0],
            "Volume": [40_000_000, 38_000_000, 42_000_000, 45_000_000, 41_000_000],
        },
        index=dates,
    )


def test_normalize_price_frame_flat_and_multiindex(sample_ohlcv: pd.DataFrame) -> None:
    clean = normalize_price_frame(sample_ohlcv, ticker="NVDA")
    assert tuple(clean.columns) == PRICE_COLUMNS
    assert isinstance(clean.index, pd.DatetimeIndex)
    assert clean.index.is_monotonic_increasing
    assert clean.index.tz is None

    # Simulate yfinance MultiIndex columns ("Close", "TSLA")
    multi = sample_ohlcv.copy()
    multi.columns = pd.MultiIndex.from_tuples([(col, "TSLA") for col in multi.columns])
    clean_multi = normalize_price_frame(multi, ticker="TSLA")
    assert tuple(clean_multi.columns) == PRICE_COLUMNS
    assert len(clean_multi) == 5


def test_normalize_price_frame_rejects_empty_and_missing_columns() -> None:
    with pytest.raises(SourceError, match="Empty"):
        normalize_price_frame(pd.DataFrame(), ticker="NVDA")

    bad_df = pd.DataFrame({"Close": [100.0]}, index=pd.date_range("2026-01-05", periods=1))
    with pytest.raises(SourceError, match="Missing required columns"):
        normalize_price_frame(bad_df, ticker="TSLA")


@pytest.mark.parametrize("ticker", ["NVDA", "TSLA"])
def test_fallback_source_fetches_and_normalizes(sample_ohlcv: pd.DataFrame, ticker: str) -> None:
    calls: list[tuple[str, date, date]] = []

    def fake_download(sym: str, start: date, end: date) -> pd.DataFrame:
        calls.append((sym, start, end))
        return sample_ohlcv

    src = FallbackSource(downloader=fake_download, min_wait_seconds=0.0, max_wait_seconds=0.0)
    df = src.history(ticker, date(2026, 1, 5), date(2026, 1, 9))

    assert len(calls) == 1
    assert calls[0][0] == ticker
    assert tuple(df.columns) == PRICE_COLUMNS
    assert len(df) == 5


def test_fallback_source_retries_transient_error_then_succeeds(sample_ohlcv: pd.DataFrame) -> None:
    attempts = 0

    def flaky_download(sym: str, start: date, end: date) -> pd.DataFrame:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise requests.Timeout("simulated timeout")
        return sample_ohlcv

    src = FallbackSource(
        downloader=flaky_download,
        max_attempts=3,
        min_wait_seconds=0.0,
        max_wait_seconds=0.0,
    )
    df = src.history("NVDA", date(2026, 1, 5), date(2026, 1, 9))

    assert attempts == 2
    assert len(df) == 5


def test_fallback_source_does_not_retry_permanent_source_error() -> None:
    attempts = 0

    def not_found_download(sym: str, start: date, end: date) -> pd.DataFrame:
        nonlocal attempts
        attempts += 1
        raise SourceError("404 ticker not found")

    src = FallbackSource(
        downloader=not_found_download,
        max_attempts=3,
        min_wait_seconds=0.0,
        max_wait_seconds=0.0,
    )
    with pytest.raises(SourceError, match="404"):
        src.history("INVALID", date(2026, 1, 5), date(2026, 1, 9))

    assert attempts == 1


def test_fallback_source_validates_date_range() -> None:
    src = FallbackSource(downloader=lambda *_: pd.DataFrame())
    with pytest.raises(SourceError, match="Invalid date range"):
        src.history("NVDA", date(2026, 2, 1), date(2026, 1, 1))


def test_parquet_cache_roundtrip_and_freshness(tmp_path: Path, sample_ohlcv: pd.DataFrame) -> None:
    cache = ParquetCache(tmp_path)
    assert cache.load("NVDA") is None
    assert cache.last_updated("NVDA") is None
    assert not cache.is_fresh("NVDA", ttl_seconds=60.0)

    clean = normalize_price_frame(sample_ohlcv, ticker="NVDA")
    saved_path = cache.save("NVDA", clean)

    assert saved_path.exists()
    assert not saved_path.with_suffix(".parquet.tmp").exists()
    assert cache.last_updated("NVDA") is not None
    assert cache.is_fresh("NVDA", ttl_seconds=60.0)

    loaded = cache.load("NVDA")
    assert loaded is not None
    pd.testing.assert_frame_equal(loaded, clean, check_freq=False)


def test_cached_price_source_hit_and_miss(tmp_path: Path, sample_ohlcv: pd.DataFrame) -> None:
    calls = 0

    def fake_download(sym: str, start: date, end: date) -> pd.DataFrame:
        nonlocal calls
        calls += 1
        return sample_ohlcv

    upstream = FallbackSource(downloader=fake_download)
    cached_src = CachedPriceSource(upstream, ParquetCache(tmp_path), ttl_seconds=3600.0)

    first = cached_src.history("TSLA", date(2026, 1, 5), date(2026, 1, 9))
    second = cached_src.history("TSLA", date(2026, 1, 5), date(2026, 1, 9))

    assert calls == 1
    assert len(first) == 5
    pd.testing.assert_frame_equal(first, second, check_freq=False)


def test_cached_price_source_degrades_gracefully_on_failure(
    tmp_path: Path,
    sample_ohlcv: pd.DataFrame,
    caplog: pytest.LogCaptureFixture,
) -> None:
    cache = ParquetCache(tmp_path)
    cache.save("NVDA", normalize_price_frame(sample_ohlcv, ticker="NVDA"))

    class BrokenSource:
        def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
            raise SourceError("upstream down")

    # ttl_seconds=0 forces a refresh attempt against BrokenSource.
    cached_src = CachedPriceSource(BrokenSource(), cache, ttl_seconds=-1.0)

    with caplog.at_level(logging.WARNING):
        df = cached_src.history("NVDA", date(2026, 1, 5), date(2026, 1, 9))

    assert len(df) == 5
    assert "degrading gracefully to cached data" in caplog.text


def test_cached_price_source_raises_when_cold_cache_and_source_fails(tmp_path: Path) -> None:
    class BrokenSource:
        def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
            raise SourceError("upstream down")

    cached_src = CachedPriceSource(BrokenSource(), ParquetCache(tmp_path))
    with pytest.raises(SourceError, match="upstream down"):
        cached_src.history("NVDA", date(2026, 1, 5), date(2026, 1, 9))
