"""Deterministic offline tests for 2+1 universe loading and 3-series date alignment."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from market_monitor.data.schema import (
    BENCHMARK_INSTRUMENT,
    DEFAULT_FREQUENCY,
    DEFAULT_INSTRUMENTS,
    DEFAULT_LOOKBACK_DAYS,
    SourceError,
)
from market_monitor.data.universe import (
    align_close_prices,
    default_date_window,
    fetch_universe,
)


def _frame(dates: list[str], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"close": closes}, index=pd.to_datetime(dates))


def test_universe_constants_and_default_1y_window() -> None:
    assert DEFAULT_LOOKBACK_DAYS == 365
    assert DEFAULT_FREQUENCY == "1d"
    assert BENCHMARK_INSTRUMENT.ticker == "^GSPC"
    assert BENCHMARK_INSTRUMENT.is_benchmark is True

    start, end = default_date_window(end=date(2026, 12, 7))
    assert end == date(2026, 12, 7)
    assert (end - start).days == 365


def test_align_close_prices_three_series_unaligned_and_missing_dates() -> None:
    # NVDA has an extra early date; TSLA is missing 2026-01-07; ^GSPC has a NaN on 2026-01-08.
    frames = {
        "NVDA": _frame(
            ["2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"],
            [128.0, 130.0, 132.0, 131.0, 134.0, 136.0],
        ),
        "TSLA": _frame(
            ["2026-01-05", "2026-01-06", "2026-01-08", "2026-01-09"],
            [240.0, 245.0, 250.0, 255.0],
        ),
        "^GSPC": _frame(
            ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"],
            [5900.0, 5920.0, 5910.0, float("nan"), 5950.0],
        ),
    }

    aligned = align_close_prices(frames)

    assert list(aligned.columns) == ["NVDA", "TSLA", "^GSPC"]
    assert aligned.index.name == "date"
    assert aligned.index.is_monotonic_increasing
    # Only 2026-01-05, 2026-01-06, 2026-01-09 are valid across all 3 series.
    expected_dates = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-09"])
    assert list(aligned.index) == list(expected_dates)
    assert not aligned.isna().any().any()


def test_align_close_prices_raises_on_disjoint_or_empty_series() -> None:
    disjoint = {
        "NVDA": _frame(["2026-01-05", "2026-01-06"], [130.0, 132.0]),
        "TSLA": _frame(["2026-02-05", "2026-02-06"], [240.0, 245.0]),
        "^GSPC": _frame(["2026-01-05", "2026-01-06"], [5900.0, 5920.0]),
    }
    with pytest.raises(SourceError, match="No overlapping trading dates"):
        align_close_prices(disjoint)

    with pytest.raises(SourceError, match="Missing or empty"):
        align_close_prices({"NVDA": pd.DataFrame()})


def test_fetch_universe_queries_all_three_instruments_over_1y() -> None:
    requested: list[tuple[str, date, date]] = []

    class FakeSource:
        def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
            requested.append((ticker, start, end))
            return _frame(["2026-01-05", "2026-01-06"], [100.0, 105.0])

    aligned = fetch_universe(FakeSource(), instruments=DEFAULT_INSTRUMENTS, end=date(2026, 12, 7))

    assert [ticker for ticker, _, _ in requested] == ["NVDA", "TSLA", "^GSPC"]
    assert all((end - start).days == 365 for _, start, end in requested)
    assert list(aligned.columns) == ["NVDA", "TSLA", "^GSPC"]
    assert len(aligned) == 2
