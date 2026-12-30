"""Unit tests for the MarketPulse Dash application, callbacks, charts, and error handling."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from market_monitor.app.callbacks import (
    _UniverseMemoryCache,
    compute_dashboard_payload,
    resolve_period_dates,
)
from market_monitor.app.charts import build_primary_chart
from market_monitor.app.main import create_app
from market_monitor.config import Settings
from market_monitor.data.schema import SourceError


class FakePriceSource:
    """Deterministic in-memory PriceSource for offline Dash callback tests."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: int = 0

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        self.calls += 1
        if self.fail:
            raise SourceError(f"Simulated outage for {ticker}")

        dates = pd.bdate_range(start=start, end=end, name="date")
        if len(dates) == 0:
            raise SourceError(f"No business days between {start} and {end}")

        base_map = {"NVDA": 120.0, "TSLA": 240.0, "^GSPC": 5400.0}
        drift_map = {"NVDA": 0.0018, "TSLA": 0.0009, "^GSPC": 0.0005}
        base = base_map.get(ticker, 100.0)
        drift = drift_map.get(ticker, 0.0004)
        idx = np.arange(len(dates), dtype=float)
        wave = 1.0 + 0.02 * np.sin(idx / 6.0)
        close = base * np.power(1.0 + drift, idx) * wave
        return pd.DataFrame(
            {
                "open": close * 0.995,
                "high": close * 1.01,
                "low": close * 0.99,
                "close": close,
                "volume": np.full(len(dates), 1_000_000.0),
            },
            index=dates,
        )


@pytest.mark.parametrize(
    ("period", "expected_min_days"),
    [
        ("3M", 89),
        ("6M", 179),
        ("1Y", 364),
        ("YTD", 1),
    ],
)
def test_resolve_period_dates(period: str, expected_min_days: int) -> None:
    ref_day = date(2026, 6, 15)
    start, end = resolve_period_dates(period, end=ref_day)
    assert end == ref_day
    assert (end - start).days >= expected_min_days


@pytest.mark.parametrize("mode", ["base100", "spread", "raw"])
def test_compute_dashboard_payload_3_series(mode: str) -> None:
    source = FakePriceSource()
    cfg = Settings(data_source="fallback", app_version="1.0.0")
    payload = compute_dashboard_payload(
        source=source,
        selected_tickers=["NVDA", "TSLA", "^GSPC"],
        period_key="1Y",
        chart_mode=mode,
        settings=cfg,
        today=date(2026, 6, 15),
    )

    assert len(payload.primary_fig.data) >= 2
    assert len(payload.spread_fig.data) == 2
    assert len(payload.drawdown_fig.data) == 3
    assert len(payload.rolling_vol_fig.data) == 3
    assert len(payload.correlation_fig.data) == 1
    assert "Source: fallback" in payload.status_text
    assert "1d" in payload.status_text
    assert "v1.0.0" in payload.status_text
    assert payload.error_banner.children is None

    if mode == "base100":
        for trace in payload.primary_fig.data:
            assert trace.y[0] == pytest.approx(100.0)


def test_compute_dashboard_payload_handles_source_error_without_crash() -> None:
    source = FakePriceSource(fail=True)
    cfg = Settings(data_source="fallback", app_version="1.0.0")
    payload = compute_dashboard_payload(
        source=source,
        selected_tickers=["NVDA", "TSLA", "^GSPC"],
        period_key="1Y",
        chart_mode="base100",
        settings=cfg,
        today=date(2026, 6, 15),
    )

    assert len(payload.primary_fig.data) == 0
    assert payload.error_banner.children is not None
    assert "Unable to load market data" in str(payload.error_banner)


def test_compute_dashboard_payload_handles_empty_selection_gracefully() -> None:
    source = FakePriceSource()
    cfg = Settings()
    payload = compute_dashboard_payload(
        source=source,
        selected_tickers=[],
        period_key="1Y",
        chart_mode="base100",
        settings=cfg,
    )

    assert source.calls == 0
    assert len(payload.primary_fig.data) == 0
    assert "Select at least one instrument" in str(payload.error_banner)


def test_memory_cache_reuses_result_until_force_refresh() -> None:
    source = FakePriceSource()
    cache = _UniverseMemoryCache(ttl_seconds=60.0)
    cfg = Settings()

    compute_dashboard_payload(
        source=source,
        selected_tickers=["NVDA", "^GSPC"],
        period_key="3M",
        chart_mode="base100",
        settings=cfg,
        cache=cache,
        today=date(2026, 6, 15),
    )
    assert source.calls == 2

    # Second call with same parameters uses cache -> no extra upstream calls.
    compute_dashboard_payload(
        source=source,
        selected_tickers=["NVDA", "^GSPC"],
        period_key="3M",
        chart_mode="base100",
        settings=cfg,
        cache=cache,
        today=date(2026, 6, 15),
    )
    assert source.calls == 2

    # Manual refresh bypasses TTL cache.
    compute_dashboard_payload(
        source=source,
        selected_tickers=["NVDA", "^GSPC"],
        period_key="3M",
        chart_mode="base100",
        settings=cfg,
        cache=cache,
        force_refresh=True,
        today=date(2026, 6, 15),
    )
    assert source.calls == 4


def test_create_app_registers_callbacks_and_health_route() -> None:
    dash_app = create_app(price_source=FakePriceSource())
    assert len(dash_app.callback_map) >= 1

    client = dash_app.server.test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_build_primary_chart_handles_empty_dataframe() -> None:
    fig = build_primary_chart(pd.DataFrame(), mode="base100")
    assert len(fig.data) == 0
    assert len(fig.layout.annotations) == 1
