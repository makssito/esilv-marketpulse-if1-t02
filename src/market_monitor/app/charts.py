"""Pure Plotly figure builders for the MarketPulse Dash dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from market_monitor.analytics import (
    correlation_matrix,
    drawdown,
    normalize_base_100,
    relative_performance_spread,
    rolling_vol,
    simple_returns,
)
from market_monitor.data.schema import BENCHMARK_INSTRUMENT, DEFAULT_INSTRUMENTS

BG_COLOR = "#0f172a"
PANEL_COLOR = "#162033"
GRID_COLOR = "#24324a"
TEXT_COLOR = "#e2e8f0"
MUTED_TEXT = "#94a3b8"

SERIES_COLORS: dict[str, str] = {
    "NVDA": "#ec4899",
    "TSLA": "#38bdf8",
    BENCHMARK_INSTRUMENT.ticker: "#f8fafc",
}

TICKER_LABELS: dict[str, str] = {
    inst.ticker: (
        f"{inst.name} ({inst.ticker}) [Benchmark]"
        if inst.is_benchmark
        else f"{inst.name} ({inst.ticker})"
    )
    for inst in DEFAULT_INSTRUMENTS
}


def _color_for(ticker: str) -> str:
    return SERIES_COLORS.get(ticker, "#a78bfa")


def _label_for(ticker: str) -> str:
    return TICKER_LABELS.get(ticker, ticker)


def _apply_dark_layout(
    fig: go.Figure,
    *,
    title: str,
    yaxis_title: str,
    xaxis_title: str = "Date (Daily, 1d)",
    height: int = 380,
) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": TEXT_COLOR}, "x": 0.01},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=BG_COLOR,
        font={"color": TEXT_COLOR, "family": "Inter, system-ui, sans-serif", "size": 12},
        height=height,
        margin={"l": 56, "r": 24, "t": 48, "b": 46},
        hovermode="x unified",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"size": 11},
        },
        xaxis={
            "title": xaxis_title,
            "gridcolor": GRID_COLOR,
            "zerolinecolor": GRID_COLOR,
            "showspikes": True,
        },
        yaxis={
            "title": yaxis_title,
            "gridcolor": GRID_COLOR,
            "zerolinecolor": GRID_COLOR,
        },
    )
    return fig


def build_empty_figure(message: str, *, title: str = "MarketPulse", height: int = 360) -> go.Figure:
    """Return a clean dark placeholder figure displaying an explicit status message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 14, "color": MUTED_TEXT},
    )
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": TEXT_COLOR}, "x": 0.01},
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=BG_COLOR,
        height=height,
        margin={"l": 40, "r": 24, "t": 48, "b": 40},
        xaxis={"visible": False},
        yaxis={"visible": False},
    )
    return fig


def build_primary_chart(
    prices_df: pd.DataFrame,
    *,
    mode: str = "base100",
    period_label: str = "1Y",
    benchmark: str = BENCHMARK_INSTRUMENT.ticker,
) -> go.Figure:
    """Build the main comparative chart in Base 100, Spread vs S&P 500, or Raw Close mode."""
    if prices_df.empty:
        return build_empty_figure("No market data available for the selected universe.")

    if mode == "spread":
        return build_spread_chart(prices_df, period_label=period_label, benchmark=benchmark)

    if mode == "raw":
        fig = go.Figure()
        for col in prices_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=prices_df.index,
                    y=prices_df[col],
                    mode="lines",
                    name=_label_for(col),
                    line={
                        "color": _color_for(col),
                        "width": 2.4 if col != benchmark else 1.8,
                        "dash": "dot" if col == benchmark else "solid",
                    },
                    hovertemplate="%{y:,.2f} USD<extra>%{fullData.name}</extra>",
                )
            )
        return _apply_dark_layout(
            fig,
            title=f"Closing Prices ({period_label} | Daily 1d)",
            yaxis_title="Close Price (USD / Index pts)",
            height=410,
        )

    base100 = normalize_base_100(prices_df)
    fig = go.Figure()
    for col in base100.columns:
        is_bench = col == benchmark
        fig.add_trace(
            go.Scatter(
                x=base100.index,
                y=base100[col],
                mode="lines",
                name=_label_for(col),
                line={
                    "color": _color_for(col),
                    "width": 2.0 if is_bench else 2.5,
                    "dash": "dash" if is_bench else "solid",
                },
                hovertemplate="%{y:.2f} (Base 100)<extra>%{fullData.name}</extra>",
            )
        )
    fig.add_hline(y=100.0, line_dash="dot", line_color="#475569", line_width=1)
    return _apply_dark_layout(
        fig,
        title=f"Performance Comparison — Base = 100 ({period_label} | Daily 1d)",
        yaxis_title="Indexed Performance (Base = 100)",
        height=410,
    )


def build_spread_chart(
    prices_df: pd.DataFrame,
    *,
    period_label: str = "1Y",
    benchmark: str = BENCHMARK_INSTRUMENT.ticker,
) -> go.Figure:
    """Plot cumulative relative performance spread vs benchmark in percentage points."""
    if prices_df.empty or benchmark not in prices_df.columns:
        return build_empty_figure(
            f"Select the benchmark ({benchmark}) with at least one equity to view spreads.",
            title="Relative Spread vs S&P 500",
        )
    spread_df = relative_performance_spread(prices_df, benchmark=benchmark)
    if spread_df.empty:
        return build_empty_figure(
            "Select at least one equity (NVDA or TSLA) to compare against the S&P 500.",
            title="Relative Spread vs S&P 500",
        )
    fig = go.Figure()
    for col in spread_df.columns:
        fig.add_trace(
            go.Scatter(
                x=spread_df.index,
                y=spread_df[col],
                mode="lines",
                name=f"{col} vs S&P 500",
                line={"color": _color_for(col), "width": 2.3},
                hovertemplate="%{y:+.2f} pp<extra>%{fullData.name}</extra>",
            )
        )
    fig.add_hline(y=0.0, line_dash="dot", line_color="#94a3b8", line_width=1)
    return _apply_dark_layout(
        fig,
        title=f"Relative Performance Spread vs S&P 500 ({period_label} | Base-100 pts)",
        yaxis_title="Spread vs S&P 500 (pp)",
        height=350,
    )


def build_drawdown_chart(
    prices_df: pd.DataFrame,
    *,
    benchmark: str = BENCHMARK_INSTRUMENT.ticker,
) -> go.Figure:
    """Plot running peak-to-trough drawdown (%) for each selected instrument."""
    if prices_df.empty:
        return build_empty_figure("No data available to compute drawdowns.", title="Drawdown (%)")
    fig = go.Figure()
    for col in prices_df.columns:
        dd_pct = drawdown(prices_df[col]) * 100.0
        fig.add_trace(
            go.Scatter(
                x=dd_pct.index,
                y=dd_pct,
                mode="lines",
                fill="tozeroy" if col != benchmark else "none",
                name=_label_for(col),
                line={
                    "color": _color_for(col),
                    "width": 1.8 if col == benchmark else 2.2,
                    "dash": "dash" if col == benchmark else "solid",
                },
                hovertemplate="%{y:.2f}%<extra>%{fullData.name}</extra>",
            )
        )
    return _apply_dark_layout(
        fig,
        title="Historical Drawdown (Peak-to-Trough, %)",
        yaxis_title="Drawdown (%)",
        height=340,
    )


def build_rolling_vol_chart(
    prices_df: pd.DataFrame,
    *,
    window: int = 21,
    benchmark: str = BENCHMARK_INSTRUMENT.ticker,
) -> go.Figure:
    """Plot trailing annualised rolling volatility (%) over `window` trading days."""
    if len(prices_df) <= window:
        return build_empty_figure(
            f"At least {window + 1} aligned trading days are required for {window}D volatility.",
            title=f"Rolling {window}D Annualised Volatility (%)",
        )
    fig = go.Figure()
    for col in prices_df.columns:
        rets = simple_returns(prices_df[col])
        rvol_pct = rolling_vol(rets, window=window) * 100.0
        fig.add_trace(
            go.Scatter(
                x=rvol_pct.index,
                y=rvol_pct,
                mode="lines",
                name=_label_for(col),
                line={
                    "color": _color_for(col),
                    "width": 1.8 if col == benchmark else 2.2,
                    "dash": "dash" if col == benchmark else "solid",
                },
                hovertemplate="%{y:.1f}%<extra>%{fullData.name}</extra>",
            )
        )
    return _apply_dark_layout(
        fig,
        title=f"Rolling {window}-Day Annualised Volatility (%)",
        yaxis_title="Annualised Volatility (%)",
        height=340,
    )


def build_correlation_heatmap(prices_df: pd.DataFrame) -> go.Figure:
    """Plot pairwise daily return correlation heatmap across selected series."""
    if prices_df.shape[1] < 2 or len(prices_df) < 3:
        return build_empty_figure(
            "Select at least 2 instruments with sufficient history to compute correlations.",
            title="Daily Return Correlation Matrix",
        )
    rets_df = prices_df.apply(simple_returns).dropna()
    corr = correlation_matrix(rets_df)
    if corr.empty:
        return build_empty_figure(
            "Insufficient overlapping returns for correlation matrix.",
            title="Daily Return Correlation Matrix",
        )

    labels = list(corr.columns)
    values = corr.to_numpy(dtype=float)
    text_matrix = [[f"{val:.2f}" for val in row] for row in values]

    fig = go.Figure(
        data=go.Heatmap(
            z=values,
            x=labels,
            y=labels,
            zmin=-1.0,
            zmax=1.0,
            colorscale="RdBu",
            text=text_matrix,
            texttemplate="%{text}",
            textfont={"size": 13, "color": "#0f172a"},
            hovertemplate="%{x} vs %{y}: %{z:.3f}<extra></extra>",
        )
    )
    fig.update_layout(
        title={
            "text": "Daily Return Correlation Matrix (Pearson)",
            "font": {"size": 15, "color": TEXT_COLOR},
            "x": 0.01,
        },
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=BG_COLOR,
        font={"color": TEXT_COLOR, "family": "Inter, system-ui, sans-serif", "size": 12},
        height=340,
        margin={"l": 64, "r": 24, "t": 48, "b": 48},
    )
    return fig
