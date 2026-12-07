"""Smoke tests verifying the initialized project skeleton."""

from __future__ import annotations

import pandas as pd
import pytest

from market_monitor.analytics.risk import (
    annualised_vol,
    drawdown,
    sharpe_ratio,
    simple_returns,
    var_historical,
)
from market_monitor.app.main import create_app
from market_monitor.data.schema import DEFAULT_INSTRUMENTS


@pytest.fixture
def sample_prices() -> pd.Series:
    return pd.Series([100.0, 120.0, 90.0, 150.0, 135.0])


def test_default_instruments_defined() -> None:
    tickers = {inst.ticker for inst in DEFAULT_INSTRUMENTS}
    benchmarks = [inst for inst in DEFAULT_INSTRUMENTS if inst.is_benchmark]
    assert tickers == {"NVDA", "TSLA", "^GSPC"}
    assert len(benchmarks) == 1
    assert benchmarks[0].ticker == "^GSPC"
    assert all(inst.bloomberg_ticker and inst.exchange for inst in DEFAULT_INSTRUMENTS)


def test_drawdown_is_never_positive(sample_prices: pd.Series) -> None:
    dd = drawdown(sample_prices)
    assert (dd <= 0.0).all()
    assert dd.min() == pytest.approx(-0.25)


@pytest.mark.parametrize("level", [0.95, 0.99])
def test_var_historical_is_positive_on_losses(sample_prices: pd.Series, level: float) -> None:
    rets = simple_returns(sample_prices)
    assert var_historical(rets, level=level) > 0.0


def test_annualised_vol_and_sharpe(sample_prices: pd.Series) -> None:
    rets = simple_returns(sample_prices)
    assert annualised_vol(rets) > 0.0
    assert isinstance(sharpe_ratio(rets), float)


def test_dash_app_instantiates() -> None:
    dash_app = create_app()
    assert dash_app.server is not None
