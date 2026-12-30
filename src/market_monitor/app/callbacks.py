"""Reactive Dash callbacks, TTL data loader, and KPI/table renderers."""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, ctx, html

from market_monitor.analytics import (
    InstrumentMetrics,
    compute_universe_metrics,
    normalize_base_100,
)
from market_monitor.app.charts import (
    SERIES_COLORS,
    build_correlation_heatmap,
    build_drawdown_chart,
    build_empty_figure,
    build_primary_chart,
    build_rolling_vol_chart,
    build_spread_chart,
)
from market_monitor.config import Settings
from market_monitor.data.schema import (
    BENCHMARK_INSTRUMENT,
    DEFAULT_FREQUENCY,
    DEFAULT_INSTRUMENTS,
    DEFAULT_LOOKBACK_DAYS,
    Instrument,
    SourceError,
)
from market_monitor.data.source import PriceSource
from market_monitor.data.universe import fetch_universe

log = logging.getLogger(__name__)

_INSTRUMENT_BY_TICKER: dict[str, Instrument] = {inst.ticker: inst for inst in DEFAULT_INSTRUMENTS}

PERIOD_LOOKBACK_DAYS: dict[str, int] = {
    "3M": 90,
    "6M": 180,
    "1Y": DEFAULT_LOOKBACK_DAYS,
}


@dataclass(frozen=True)
class DashboardPayload:
    """Typed bundle returned by `compute_dashboard_payload` and wired to Dash outputs."""

    primary_fig: go.Figure
    spread_fig: go.Figure
    drawdown_fig: go.Figure
    rolling_vol_fig: go.Figure
    correlation_fig: go.Figure
    kpi_cards: Any
    data_table: Any
    status_text: str
    error_banner: Any


def resolve_period_dates(period_key: str, end: date | None = None) -> tuple[date, date]:
    """Resolve a UI period code ('3M', '6M', 'YTD', '1Y') into a [start, end] date tuple."""
    end_date = end or date.today()
    key = (period_key or "1Y").upper()
    if key == "YTD":
        start_date = date(end_date.year, 1, 1)
        if start_date == end_date:
            start_date = end_date - timedelta(days=7)
        return start_date, end_date
    lookback = PERIOD_LOOKBACK_DAYS.get(key, DEFAULT_LOOKBACK_DAYS)
    return end_date - timedelta(days=lookback), end_date


class _UniverseMemoryCache:
    """Lightweight in-memory TTL cache shared across Dash callbacks."""

    def __init__(self, ttl_seconds: float = 45.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: dict[tuple[tuple[str, ...], date, date], tuple[float, pd.DataFrame]] = {}

    def get_or_fetch(
        self,
        source: PriceSource,
        instruments: Sequence[Instrument],
        start: date,
        end: date,
        *,
        force_refresh: bool = False,
    ) -> pd.DataFrame:
        key = (tuple(inst.ticker for inst in instruments), start, end)
        now = time.monotonic()
        if not force_refresh and key in self._store:
            ts, df = self._store[key]
            if (now - ts) <= self._ttl_seconds:
                return df
        df = fetch_universe(source, instruments=instruments, start=start, end=end)
        self._store[key] = (now, df)
        return df


def _format_pct(value: float, *, signed: bool = False) -> str:
    fmt = "{:+.2%}" if signed else "{:.2%}"
    return fmt.format(value)


def _format_pp(value: float | None) -> str:
    if value is None:
        return "Benchmark"
    return f"{value * 100.0:+.2f} pp"


def _ticker_badge(ticker: str) -> html.Span:
    color = SERIES_COLORS.get(ticker, "#a78bfa")
    is_bench = ticker == BENCHMARK_INSTRUMENT.ticker
    label = "S&P 500" if is_bench else ticker
    return html.Span(
        [
            html.Span(
                style={
                    "display": "inline-block",
                    "width": "8px",
                    "height": "8px",
                    "borderRadius": "50%",
                    "backgroundColor": color,
                    "marginRight": "8px",
                }
            ),
            html.Strong(label, style={"color": "#f8fafc"}),
            html.Span(
                " (Bench)" if is_bench else "",
                style={"color": "#94a3b8", "fontSize": "11px"},
            ),
        ]
    )


def render_kpi_cards(
    metrics: dict[str, InstrumentMetrics],
    *,
    period_label: str,
) -> html.Div:
    """Render the 3 MarketPulse summary KPI cards (Performance, Volatility/DD, Sharpe/VaR)."""
    if not metrics:
        return html.Div()

    perf_rows = []
    vol_rows = []
    risk_rows = []

    for ticker, item in metrics.items():
        ret_color = "#34d399" if item.total_return >= 0 else "#f87171"
        spread_color = (
            "#94a3b8"
            if item.spread_vs_benchmark is None
            else ("#34d399" if item.spread_vs_benchmark >= 0 else "#f87171")
        )
        perf_rows.append(
            html.Tr(
                [
                    html.Td(_ticker_badge(ticker)),
                    html.Td(f"{item.last_price:,.2f}"),
                    html.Td(
                        _format_pct(item.total_return, signed=True),
                        style={"color": ret_color, "fontWeight": "700"},
                    ),
                    html.Td(
                        _format_pp(item.spread_vs_benchmark),
                        style={"color": spread_color, "fontWeight": "600"},
                    ),
                ]
            )
        )
        vol_rows.append(
            html.Tr(
                [
                    html.Td(_ticker_badge(ticker)),
                    html.Td(
                        _format_pct(item.annualised_vol),
                        style={"color": "#f8fafc", "fontWeight": "700"},
                    ),
                    html.Td(
                        _format_pct(item.max_drawdown),
                        style={"color": "#f87171", "fontWeight": "600"},
                    ),
                ]
            )
        )
        risk_rows.append(
            html.Tr(
                [
                    html.Td(_ticker_badge(ticker)),
                    html.Td(
                        f"{item.sharpe_ratio:.2f}",
                        style={"color": "#38bdf8", "fontWeight": "700"},
                    ),
                    html.Td(_format_pct(item.var_95)),
                    html.Td(_format_pct(item.var_99)),
                ]
            )
        )

    card_title_style = {
        "margin": "0 0 10px 0",
        "fontSize": "14px",
        "fontWeight": "700",
        "color": "#f8fafc",
        "letterSpacing": "0.01em",
    }

    return html.Div(
        [
            html.Div(
                [
                    html.H4(
                        f"Performance ({period_label}) & Spread vs S&P 500", style=card_title_style
                    ),
                    html.Table(
                        [
                            html.Thead(
                                html.Tr(
                                    [
                                        html.Th("Instrument"),
                                        html.Th("Last Close"),
                                        html.Th("Return"),
                                        html.Th("vs S&P 500"),
                                    ]
                                )
                            ),
                            html.Tbody(perf_rows),
                        ],
                        className="mp-table",
                    ),
                ],
                className="mp-card",
            ),
            html.Div(
                [
                    html.H4("Annualised Volatility & Max Drawdown", style=card_title_style),
                    html.Table(
                        [
                            html.Thead(
                                html.Tr(
                                    [
                                        html.Th("Instrument"),
                                        html.Th("Ann. Vol (252d)"),
                                        html.Th("Max Drawdown"),
                                    ]
                                )
                            ),
                            html.Tbody(vol_rows),
                        ],
                        className="mp-table",
                    ),
                ],
                className="mp-card",
            ),
            html.Div(
                [
                    html.H4("Sharpe Ratio & Daily Historical VaR", style=card_title_style),
                    html.Table(
                        [
                            html.Thead(
                                html.Tr(
                                    [
                                        html.Th("Instrument"),
                                        html.Th("Sharpe"),
                                        html.Th("VaR 95%"),
                                        html.Th("VaR 99%"),
                                    ]
                                )
                            ),
                            html.Tbody(risk_rows),
                        ],
                        className="mp-table",
                    ),
                ],
                className="mp-card",
            ),
        ],
        className="mp-grid-3",
    )


def render_data_table(prices_df: pd.DataFrame) -> html.Div:
    """Render the latest 15 aligned trading days (close prices and Base 100 values)."""
    if prices_df.empty:
        return html.P("No aligned market observations to display.", style={"color": "#94a3b8"})

    base100 = normalize_base_100(prices_df)
    recent_prices = prices_df.tail(15).iloc[::-1]
    recent_b100 = base100.loc[recent_prices.index]

    headers = [html.Th("Date")]
    for col in prices_df.columns:
        headers.append(html.Th(f"{col} Close"))
        headers.append(html.Th(f"{col} (Base 100)"))

    rows = []
    for ts in recent_prices.index:
        date_str = pd.Timestamp(ts).strftime("%Y-%m-%d")
        cells = [html.Td(date_str)]
        for col in prices_df.columns:
            cells.append(html.Td(f"{recent_prices.loc[ts, col]:,.2f}"))
            cells.append(html.Td(f"{recent_b100.loc[ts, col]:.2f}"))
        rows.append(html.Tr(cells))

    return html.Div(
        [
            html.H4(
                f"Latest Aligned Common-Date Observations ({len(prices_df)} trading days total)",
                style={"margin": "0 0 12px 0", "color": "#f8fafc"},
            ),
            html.Div(
                html.Table(
                    [html.Thead(html.Tr(headers)), html.Tbody(rows)],
                    className="mp-table",
                ),
                style={"overflowX": "auto"},
            ),
        ]
    )


def _render_error_banner(message: str) -> html.Div:
    return html.Div(
        [
            html.Strong("Data warning: ", style={"color": "#fecaca"}),
            html.Span(message, style={"color": "#fee2e2"}),
        ],
        style={
            "backgroundColor": "rgba(185, 28, 28, 0.25)",
            "border": "1px solid #ef4444",
            "borderRadius": "10px",
            "padding": "12px 16px",
            "fontSize": "13px",
        },
    )


def compute_dashboard_payload(
    source: PriceSource,
    selected_tickers: Sequence[str] | None,
    period_key: str,
    chart_mode: str,
    settings: Settings,
    *,
    cache: _UniverseMemoryCache | None = None,
    force_refresh: bool = False,
    today: date | None = None,
) -> DashboardPayload:
    """Acquire aligned data, compute analytics, and build all Dash components safely."""
    now_str = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    tickers = [t for t in (selected_tickers or []) if t in _INSTRUMENT_BY_TICKER]

    if not tickers:
        msg = "Select at least one instrument (NVDA, TSLA, or S&P 500 ^GSPC) to display analytics."
        empty = build_empty_figure(msg)
        return DashboardPayload(
            primary_fig=empty,
            spread_fig=empty,
            drawdown_fig=empty,
            rolling_vol_fig=empty,
            correlation_fig=empty,
            kpi_cards=html.Div(),
            data_table=html.P(msg, style={"color": "#94a3b8"}),
            status_text=(
                f"Source: {settings.data_source} | Status: waiting for selection | "
                f"v{settings.app_version}"
            ),
            error_banner=_render_error_banner(msg),
        )

    instruments = [_INSTRUMENT_BY_TICKER[t] for t in tickers]
    start_date, end_date = resolve_period_dates(period_key, end=today)

    try:
        if cache is not None:
            prices_df = cache.get_or_fetch(
                source,
                instruments,
                start_date,
                end_date,
                force_refresh=force_refresh,
            )
        else:
            prices_df = fetch_universe(
                source, instruments=instruments, start=start_date, end=end_date
            )
    except (SourceError, ValueError, RuntimeError) as exc:
        log.warning("Dashboard refresh failed (%s): %s", tickers, exc)
        err_msg = (
            f"Unable to load market data ({exc}). "
            "Check network connectivity or retry — the dashboard remains operational."
        )
        empty = build_empty_figure("Market data temporarily unavailable.")
        return DashboardPayload(
            primary_fig=empty,
            spread_fig=empty,
            drawdown_fig=empty,
            rolling_vol_fig=empty,
            correlation_fig=empty,
            kpi_cards=html.Div(),
            data_table=html.P(err_msg, style={"color": "#fca5a5"}),
            status_text=(
                f"Source: {settings.data_source} | Last attempt: {now_str} | "
                f"v{settings.app_version}"
            ),
            error_banner=_render_error_banner(err_msg),
        )

    metrics = compute_universe_metrics(prices_df, benchmark=BENCHMARK_INSTRUMENT.ticker)
    period_label = (period_key or "1Y").upper()

    primary_fig = build_primary_chart(
        prices_df,
        mode=chart_mode or "base100",
        period_label=period_label,
        benchmark=BENCHMARK_INSTRUMENT.ticker,
    )
    spread_fig = build_spread_chart(
        prices_df,
        period_label=period_label,
        benchmark=BENCHMARK_INSTRUMENT.ticker,
    )
    drawdown_fig = build_drawdown_chart(prices_df, benchmark=BENCHMARK_INSTRUMENT.ticker)
    rolling_vol_fig = build_rolling_vol_chart(
        prices_df, window=21, benchmark=BENCHMARK_INSTRUMENT.ticker
    )
    correlation_fig = build_correlation_heatmap(prices_df)

    first_day = pd.Timestamp(prices_df.index.min()).strftime("%Y-%m-%d")
    last_day = pd.Timestamp(prices_df.index.max()).strftime("%Y-%m-%d")
    status_text = (
        f"Source: {settings.data_source} | {first_day} → {last_day} "
        f"({len(prices_df)}d, {DEFAULT_FREQUENCY}) | Updated: {now_str} | "
        f"v{settings.app_version}"
    )

    warning_banner: Any = html.Div()
    if len(prices_df) < 2:
        warning_banner = _render_error_banner(
            "Fewer than 2 common trading dates were returned; return and volatility metrics "
            "require at least 2 observations."
        )

    return DashboardPayload(
        primary_fig=primary_fig,
        spread_fig=spread_fig,
        drawdown_fig=drawdown_fig,
        rolling_vol_fig=rolling_vol_fig,
        correlation_fig=correlation_fig,
        kpi_cards=render_kpi_cards(metrics, period_label=period_label),
        data_table=render_data_table(prices_df),
        status_text=status_text,
        error_banner=warning_banner,
    )


def register_callbacks(
    dash_app: Dash,
    *,
    source: PriceSource,
    settings: Settings,
) -> None:
    """Register all reactive callbacks on the Dash application instance."""
    memory_cache = _UniverseMemoryCache(ttl_seconds=45.0)

    @dash_app.callback(
        Output("price-chart", "figure"),
        Output("spread-chart", "figure"),
        Output("drawdown-chart", "figure"),
        Output("rolling-vol-chart", "figure"),
        Output("correlation-chart", "figure"),
        Output("kpi-cards-container", "children"),
        Output("data-table-container", "children"),
        Output("status-banner", "children"),
        Output("error-banner", "children"),
        Input("ticker-dropdown", "value"),
        Input("period-selector", "value"),
        Input("chart-mode-selector", "value"),
        Input("refresh-interval", "n_intervals"),
        Input("refresh-button", "n_clicks"),
    )
    def update_dashboard(
        selected_tickers: list[str] | str | None,
        period_key: str,
        chart_mode: str,
        _n_intervals: int,
        _n_clicks: int,
    ) -> tuple[Any, ...]:
        if isinstance(selected_tickers, str):
            tickers_list = [selected_tickers]
        else:
            tickers_list = list(selected_tickers or [])

        force_refresh = ctx.triggered_id == "refresh-button"
        payload = compute_dashboard_payload(
            source=source,
            selected_tickers=tickers_list,
            period_key=period_key,
            chart_mode=chart_mode,
            settings=settings,
            cache=memory_cache,
            force_refresh=force_refresh,
        )
        return (
            payload.primary_fig,
            payload.spread_fig,
            payload.drawdown_fig,
            payload.rolling_vol_fig,
            payload.correlation_fig,
            payload.kpi_cards,
            payload.data_table,
            payload.status_text,
            payload.error_banner,
        )
