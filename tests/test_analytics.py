"""Deterministic unit tests for the 3-series comparative analytics & risk layer."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from market_monitor.analytics import (
    InstrumentMetrics,
    annualised_vol,
    compute_universe_metrics,
    correlation_matrix,
    cumulative_returns,
    drawdown,
    excess_total_return,
    max_drawdown,
    normalize_base_100,
    portfolio_returns,
    portfolio_vol,
    relative_performance_spread,
    rolling_correlation,
    rolling_vol,
    sharpe_ratio,
    simple_returns,
    total_return,
    var_historical,
)


@pytest.fixture
def aligned_universe_prices() -> pd.DataFrame:
    """Deterministic 3-series universe (NVDA, TSLA, ^GSPC) over 5 trading days."""
    dates = pd.date_range("2025-01-06", periods=5, freq="B", name="date")
    return pd.DataFrame(
        {
            "NVDA": [100.0, 110.0, 99.0, 120.0, 150.0],
            "TSLA": [200.0, 210.0, 180.0, 190.0, 220.0],
            "^GSPC": [5000.0, 5050.0, 5000.0, 5150.0, 5500.0],
        },
        index=dates,
    )


@pytest.fixture
def long_universe_prices() -> pd.DataFrame:
    """Deterministic 80-day 3-series dataset for rolling volatility and correlation tests."""
    rng = np.random.default_rng(42)
    dates = pd.date_range("2025-01-02", periods=80, freq="B", name="date")
    market_shock = rng.normal(0.0005, 0.01, size=80)
    nvda_ret = 1.4 * market_shock + rng.normal(0.0008, 0.012, size=80)
    tsla_ret = 1.2 * market_shock + rng.normal(0.0002, 0.020, size=80)
    return pd.DataFrame(
        {
            "NVDA": 120.0 * np.cumprod(1.0 + nvda_ret),
            "TSLA": 250.0 * np.cumprod(1.0 + tsla_ret),
            "^GSPC": 5500.0 * np.cumprod(1.0 + market_shock),
        },
        index=dates,
    )


def test_normalize_base_100_dataframe_starts_exactly_at_100(
    aligned_universe_prices: pd.DataFrame,
) -> None:
    base100 = normalize_base_100(aligned_universe_prices)

    assert list(base100.columns) == ["NVDA", "TSLA", "^GSPC"]
    assert (base100.iloc[0] == 100.0).all()
    assert base100["NVDA"].iloc[-1] == pytest.approx(150.0)
    assert base100["TSLA"].iloc[-1] == pytest.approx(110.0)
    assert base100["^GSPC"].iloc[-1] == pytest.approx(110.0)


def test_normalize_base_100_series(aligned_universe_prices: pd.DataFrame) -> None:
    rebased = normalize_base_100(aligned_universe_prices["TSLA"])
    assert rebased.iloc[0] == 100.0
    assert rebased.iloc[-1] == pytest.approx(110.0)


@pytest.mark.parametrize(
    "bad_input",
    [
        pd.Series(dtype="float64"),
        pd.Series([0.0, 10.0, 20.0]),
        pd.Series([-5.0, 10.0]),
        pd.DataFrame(),
        pd.DataFrame({"NVDA": [0.0, 100.0], "^GSPC": [5000.0, 5100.0]}),
    ],
)
def test_normalize_base_100_rejects_empty_or_non_positive(
    bad_input: pd.Series | pd.DataFrame,
) -> None:
    with pytest.raises(ValueError):
        normalize_base_100(bad_input)


def test_simple_and_cumulative_returns_consistency(
    aligned_universe_prices: pd.DataFrame,
) -> None:
    nvda = aligned_universe_prices["NVDA"]
    rets = simple_returns(nvda)
    cum = cumulative_returns(rets)

    assert len(rets) == len(nvda) - 1
    assert rets.iloc[0] == pytest.approx(0.10)
    assert rets.iloc[1] == pytest.approx(-0.10)
    assert cum.iloc[-1] == pytest.approx(total_return(nvda))
    assert total_return(nvda) == pytest.approx(0.50)


def test_relative_performance_spread_and_excess_return_vs_sp500(
    aligned_universe_prices: pd.DataFrame,
) -> None:
    spread_df = relative_performance_spread(aligned_universe_prices, benchmark="^GSPC")
    assert list(spread_df.columns) == ["NVDA", "TSLA"]
    assert (spread_df.iloc[0] == 0.0).all()
    # NVDA finished at 150 vs S&P 500 at 110 -> +40 percentage points
    assert spread_df["NVDA"].iloc[-1] == pytest.approx(40.0)
    # TSLA finished at 110 vs S&P 500 at 110 -> 0 percentage points
    assert spread_df["TSLA"].iloc[-1] == pytest.approx(0.0)

    excess = excess_total_return(aligned_universe_prices, benchmark="^GSPC")
    assert excess["NVDA"] == pytest.approx(0.40)
    assert excess["TSLA"] == pytest.approx(0.0)


def test_relative_spread_missing_benchmark_raises(
    aligned_universe_prices: pd.DataFrame,
) -> None:
    with pytest.raises(ValueError, match="Benchmark column"):
        relative_performance_spread(aligned_universe_prices, benchmark="CAC40")
    with pytest.raises(ValueError, match="Benchmark column"):
        excess_total_return(aligned_universe_prices, benchmark="CAC40")


def test_drawdown_and_max_drawdown() -> None:
    prices = pd.Series([100.0, 120.0, 90.0, 150.0, 135.0])
    dd = drawdown(prices)
    assert (dd <= 0.0).all()
    assert max_drawdown(prices) == pytest.approx(-0.25)


@pytest.mark.parametrize("level", [0.90, 0.95, 0.99])
def test_var_historical_monotonic_with_confidence(
    long_universe_prices: pd.DataFrame,
    level: float,
) -> None:
    rets = simple_returns(long_universe_prices["NVDA"])
    var = var_historical(rets, level=level)
    assert isinstance(var, float)
    assert var > 0.0


def test_var_historical_99_exceeds_or_equals_95(long_universe_prices: pd.DataFrame) -> None:
    rets = simple_returns(long_universe_prices["TSLA"])
    assert var_historical(rets, level=0.99) >= var_historical(rets, level=0.95)


@pytest.mark.parametrize("bad_level", [0.0, 1.0, -0.1, 1.2])
def test_var_historical_rejects_invalid_level(bad_level: float) -> None:
    with pytest.raises(ValueError):
        var_historical(pd.Series([0.01, -0.02]), level=bad_level)


def test_rolling_vol_and_rolling_correlation(long_universe_prices: pd.DataFrame) -> None:
    rets_df = long_universe_prices.apply(simple_returns)
    rvol = rolling_vol(rets_df["NVDA"], window=21)
    assert len(rvol) == len(rets_df) - 21 + 1
    assert (rvol > 0.0).all()

    rcorr = rolling_correlation(rets_df["NVDA"], rets_df["^GSPC"], window=30)
    assert len(rcorr) == len(rets_df) - 30 + 1
    assert ((rcorr >= -1.0) & (rcorr <= 1.0)).all()


def test_correlation_matrix_properties(long_universe_prices: pd.DataFrame) -> None:
    rets_df = long_universe_prices.apply(simple_returns)
    corr = correlation_matrix(rets_df)

    assert list(corr.columns) == ["NVDA", "TSLA", "^GSPC"]
    assert np.allclose(np.diag(corr.to_numpy()), 1.0)
    assert np.allclose(corr.to_numpy(), corr.to_numpy().T)


def test_portfolio_returns_and_vol_matches_numpy_algebra(
    long_universe_prices: pd.DataFrame,
) -> None:
    rets_df = long_universe_prices[["NVDA", "TSLA"]].apply(simple_returns)
    weights = [0.6, 0.4]

    port_rets = portfolio_returns(rets_df, weights)
    expected_vol = annualised_vol(port_rets)
    assert portfolio_vol(rets_df, weights) == pytest.approx(expected_vol, rel=1e-9)


def test_edge_cases_empty_short_constant_and_nans() -> None:
    empty = pd.Series(dtype="float64")
    single = pd.Series([100.0])
    constant = pd.Series([100.0, 100.0, 100.0, 100.0])
    with_nans = pd.Series([100.0, np.nan, 110.0, np.nan, 121.0])

    assert simple_returns(empty).empty
    assert simple_returns(single).empty
    assert cumulative_returns(empty).empty
    assert total_return(empty) == 0.0
    assert total_return(single) == 0.0
    assert annualised_vol(empty) == 0.0
    assert annualised_vol(pd.Series([0.01])) == 0.0
    assert sharpe_ratio(simple_returns(constant)) == 0.0
    assert annualised_vol(simple_returns(constant)) == 0.0
    assert max_drawdown(empty) == 0.0
    assert var_historical(empty) == 0.0
    assert total_return(with_nans) == pytest.approx(0.21)
    assert rolling_vol(pd.Series([0.01, 0.02]), window=21).empty


def test_compute_universe_metrics_returns_structured_summary(
    aligned_universe_prices: pd.DataFrame,
) -> None:
    metrics = compute_universe_metrics(aligned_universe_prices, benchmark="^GSPC")

    assert set(metrics.keys()) == {"NVDA", "TSLA", "^GSPC"}
    assert isinstance(metrics["NVDA"], InstrumentMetrics)
    assert metrics["NVDA"].last_price == pytest.approx(150.0)
    assert metrics["NVDA"].total_return == pytest.approx(0.50)
    assert metrics["NVDA"].spread_vs_benchmark == pytest.approx(0.40)
    assert metrics["^GSPC"].spread_vs_benchmark is None
    assert metrics["NVDA"].max_drawdown == pytest.approx(-0.10)
