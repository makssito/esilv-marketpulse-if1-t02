"""Core risk and performance analytics (pure, typed functions)."""

from __future__ import annotations

import pandas as pd


def simple_returns(prices: pd.Series) -> pd.Series:
    """Compute simple percentage returns from a price series.

    prices: strictly positive price series ordered chronologically.
    returns: daily returns as decimals (0.01 = 1%).
    """
    return prices.pct_change().dropna()


def annualised_vol(returns: pd.Series, periods: int = 252) -> float:
    """Annualised volatility of simple returns.

    returns: periodic returns as decimals (0.01 = 1%).
    periods: trading periods per year (252 for daily data).
    """
    return float(returns.std() * (periods**0.5))


def drawdown(prices: pd.Series) -> pd.Series:
    """Compute running drawdown series (<= 0.0) from a price series.

    prices: positive price series ordered chronologically.
    """
    running_max = prices.cummax()
    return prices / running_max - 1.0


def sharpe_ratio(returns: pd.Series, rf: float = 0.0, periods: int = 252) -> float:
    """Annualised Sharpe ratio.

    returns: periodic returns as decimals.
    rf: annualised risk-free rate as decimal (e.g. 0.03 = 3%).
    periods: trading periods per year (default 252).
    """
    excess = returns - rf / periods
    std = float(excess.std())
    if std == 0.0:
        return 0.0
    return float(excess.mean() / std * (periods**0.5))


def var_historical(returns: pd.Series, level: float = 0.99) -> float:
    """Historical Value-at-Risk returned as a positive loss decimal.

    returns: periodic returns as decimals.
    level: confidence level in (0, 1), e.g. 0.95 or 0.99.
    """
    return float(-returns.quantile(1.0 - level))
