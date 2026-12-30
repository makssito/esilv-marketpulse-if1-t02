"""Core performance, comparison, and risk analytics (pure, typed functions)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import overload

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class InstrumentMetrics:
    """Summary performance and risk metrics for a single price series."""

    ticker: str
    last_price: float
    total_return: float
    spread_vs_benchmark: float | None
    annualised_vol: float
    sharpe_ratio: float
    max_drawdown: float
    var_95: float
    var_99: float


def simple_returns(prices: pd.Series) -> pd.Series:
    """Compute simple percentage returns from a price series.

    prices: strictly positive price series ordered chronologically.
    returns: periodic simple returns as decimals (0.01 = 1%).
    """
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2:
        return pd.Series(dtype="float64", index=clean.index[:0], name=prices.name)
    return clean.pct_change().dropna()


def cumulative_returns(returns: pd.Series) -> pd.Series:
    """Compute cumulative compounded returns as decimals (0.10 = +10%).

    returns: periodic simple returns as decimals.
    """
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype="float64", index=clean.index[:0], name=returns.name)
    return (1.0 + clean).cumprod() - 1.0


def total_return(prices: pd.Series) -> float:
    """Compute total period return as a decimal (0.25 = +25%).

    Returns 0.0 when fewer than 2 valid price points are available.
    """
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2:
        return 0.0
    first = float(clean.iloc[0])
    if first <= 0.0:
        raise ValueError("Initial price must be strictly positive to compute total return")
    return float(clean.iloc[-1] / first - 1.0)


@overload
def normalize_base_100(prices: pd.Series) -> pd.Series: ...


@overload
def normalize_base_100(prices: pd.DataFrame) -> pd.DataFrame: ...


def normalize_base_100(prices: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    """Rebase a price Series or aligned DataFrame so the first observation equals 100.0.

    Raises ValueError on empty data or non-positive starting prices.
    """
    if isinstance(prices, pd.Series):
        clean = pd.to_numeric(prices, errors="coerce").dropna()
        if clean.empty:
            raise ValueError("Cannot normalize an empty price series to base 100")
        first = float(clean.iloc[0])
        if first <= 0.0:
            raise ValueError("Starting price must be strictly positive for base-100 normalization")
        rebased = (clean / first) * 100.0
        rebased.iloc[0] = 100.0
        return rebased

    if prices.empty:
        raise ValueError("Cannot normalize an empty price DataFrame to base 100")
    clean_df = prices.apply(pd.to_numeric, errors="coerce").dropna()
    if clean_df.empty:
        raise ValueError("No valid overlapping rows available for base-100 normalization")
    first_row = clean_df.iloc[0]
    if (first_row <= 0.0).any():
        bad_cols = list(first_row[first_row <= 0.0].index)
        raise ValueError(f"Starting prices must be strictly positive (invalid: {bad_cols})")
    rebased_df = clean_df.div(first_row, axis=1) * 100.0
    rebased_df.iloc[0] = 100.0
    return rebased_df


def relative_performance_spread(
    prices_df: pd.DataFrame,
    benchmark: str = "^GSPC",
) -> pd.DataFrame:
    """Compute cumulative relative performance spread vs benchmark in base-100 points.

    Each column equals `base100[ticker] - base100[benchmark]`, starting at 0.0 on day 0
    (e.g. +12.5 means +12.5 percentage points ahead of the benchmark since start).
    """
    if benchmark not in prices_df.columns:
        raise ValueError(f"Benchmark column {benchmark!r} not found in price DataFrame")
    base100 = normalize_base_100(prices_df)
    others = [col for col in base100.columns if col != benchmark]
    if not others:
        return pd.DataFrame(index=base100.index)
    spread = base100[others].sub(base100[benchmark], axis=0)
    spread.iloc[0] = 0.0
    return spread


def excess_total_return(
    prices_df: pd.DataFrame,
    benchmark: str = "^GSPC",
) -> dict[str, float]:
    """Return total period return spread (instrument - benchmark) as decimals."""
    if benchmark not in prices_df.columns:
        raise ValueError(f"Benchmark column {benchmark!r} not found in price DataFrame")
    bench_ret = total_return(prices_df[benchmark])
    return {
        col: total_return(prices_df[col]) - bench_ret
        for col in prices_df.columns
        if col != benchmark
    }


def annualised_vol(returns: pd.Series, periods: int = 252) -> float:
    """Annualised volatility of simple returns (sample std * sqrt(periods)).

    returns: periodic returns as decimals (0.01 = 1%).
    periods: trading periods per year (252 for daily data).
    """
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return 0.0
    return float(clean.std(ddof=1) * (periods**0.5))


def rolling_vol(returns: pd.Series, window: int = 21, periods: int = 252) -> pd.Series:
    """Compute rolling annualised volatility over a trailing window of trading days.

    returns: periodic simple returns as decimals.
    window: trailing rolling window length (must be >= 2).
    periods: trading periods per year (252 for daily data).
    """
    if window < 2:
        raise ValueError("Rolling volatility window must be at least 2")
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < window:
        return pd.Series(dtype="float64", index=clean.index[:0], name=returns.name)
    return (clean.rolling(window=window).std(ddof=1) * (periods**0.5)).dropna()


def drawdown(prices: pd.Series) -> pd.Series:
    """Compute running drawdown series (<= 0.0) from a price series.

    prices: positive price series ordered chronologically.
    """
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype="float64", index=clean.index[:0], name=prices.name)
    running_max = clean.cummax()
    return clean / running_max - 1.0


def max_drawdown(prices: pd.Series) -> float:
    """Return the worst peak-to-trough drawdown (<= 0.0) over the price series."""
    dd = drawdown(prices)
    if dd.empty:
        return 0.0
    return float(dd.min())


def sharpe_ratio(returns: pd.Series, rf: float = 0.0, periods: int = 252) -> float:
    """Annualised Sharpe ratio.

    returns: periodic returns as decimals.
    rf: annualised risk-free rate as decimal (e.g. 0.03 = 3%).
    periods: trading periods per year (default 252).
    """
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return 0.0
    excess = clean - rf / periods
    std = float(excess.std(ddof=1))
    if std == 0.0 or np.isnan(std):
        return 0.0
    return float(excess.mean() / std * (periods**0.5))


def var_historical(returns: pd.Series, level: float = 0.99) -> float:
    """Historical Value-at-Risk returned as a positive loss decimal.

    returns: periodic returns as decimals.
    level: confidence level in (0, 1), e.g. 0.95 or 0.99.
    """
    if not (0.0 < level < 1.0):
        raise ValueError("VaR confidence level must lie strictly between 0 and 1")
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if clean.empty:
        return 0.0
    return float(-clean.quantile(1.0 - level))


def correlation_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """Compute pairwise Pearson correlation matrix across aligned return series."""
    if returns_df.empty:
        return pd.DataFrame()
    clean = returns_df.apply(pd.to_numeric, errors="coerce").dropna()
    if len(clean) < 2:
        return pd.DataFrame(index=returns_df.columns, columns=returns_df.columns, dtype="float64")
    return clean.corr()


def rolling_correlation(
    series_a: pd.Series,
    series_b: pd.Series,
    window: int = 63,
) -> pd.Series:
    """Compute trailing rolling Pearson correlation between two aligned return series."""
    if window < 2:
        raise ValueError("Rolling correlation window must be at least 2")
    aligned = pd.concat(
        [pd.to_numeric(series_a, errors="coerce"), pd.to_numeric(series_b, errors="coerce")],
        axis=1,
        join="inner",
    ).dropna()
    if len(aligned) < window:
        return pd.Series(dtype="float64", index=aligned.index[:0])
    return aligned.iloc[:, 0].rolling(window=window).corr(aligned.iloc[:, 1]).dropna()


def portfolio_returns(returns_df: pd.DataFrame, weights: Sequence[float]) -> pd.Series:
    """Compute weighted portfolio return series using NumPy matrix multiplication (R @ w)."""
    clean = returns_df.apply(pd.to_numeric, errors="coerce").dropna()
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1 or len(w) != clean.shape[1]:
        raise ValueError("Weights length must match number of columns in returns_df")
    if clean.empty:
        return pd.Series(dtype="float64", index=clean.index[:0], name="portfolio")
    values = clean.to_numpy(dtype=float) @ w
    return pd.Series(values, index=clean.index, name="portfolio")


def portfolio_vol(
    returns_df: pd.DataFrame,
    weights: Sequence[float],
    periods: int = 252,
) -> float:
    """Compute annualised portfolio volatility: sqrt(w^T @ Cov @ w) * sqrt(periods)."""
    clean = returns_df.apply(pd.to_numeric, errors="coerce").dropna()
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1 or len(w) != clean.shape[1]:
        raise ValueError("Weights length must match number of columns in returns_df")
    if len(clean) < 2:
        return 0.0
    cov = clean.cov(ddof=1).to_numpy(dtype=float)
    variance = float(w @ cov @ w)
    if variance <= 0.0:
        return 0.0
    return float(np.sqrt(variance) * np.sqrt(periods))


def compute_universe_metrics(
    prices_df: pd.DataFrame,
    benchmark: str = "^GSPC",
    rf: float = 0.0,
    periods: int = 252,
) -> dict[str, InstrumentMetrics]:
    """Compute the full set of comparative KPIs for every ticker in an aligned price frame."""
    if prices_df.empty:
        return {}
    clean_df = prices_df.apply(pd.to_numeric, errors="coerce").dropna()
    if clean_df.empty:
        return {}

    bench_ret: float | None = (
        total_return(clean_df[benchmark]) if benchmark in clean_df.columns else None
    )

    metrics: dict[str, InstrumentMetrics] = {}
    for ticker in clean_df.columns:
        series = clean_df[ticker]
        rets = simple_returns(series)
        tot_ret = total_return(series)
        spread = None if bench_ret is None or ticker == benchmark else float(tot_ret - bench_ret)
        metrics[ticker] = InstrumentMetrics(
            ticker=ticker,
            last_price=float(series.iloc[-1]),
            total_return=tot_ret,
            spread_vs_benchmark=spread,
            annualised_vol=annualised_vol(rets, periods=periods),
            sharpe_ratio=sharpe_ratio(rets, rf=rf, periods=periods),
            max_drawdown=max_drawdown(series),
            var_95=var_historical(rets, level=0.95),
            var_99=var_historical(rets, level=0.99),
        )
    return metrics
