"""Dash layout components and MarketPulse V2.0 dark visual styling."""

from __future__ import annotations

from dash import dcc, html

from market_monitor.config import Settings
from market_monitor.data.schema import DEFAULT_INSTRUMENTS

INDEX_STRING = """<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                background: linear-gradient(135deg, #0b1120 0%, #111827 55%, #1e1b4b 100%);
                color: #e2e8f0;
                font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                min-height: 100vh;
            }
            .Select-control {
                background-color: #0f172a !important;
                border: 1px solid #334155 !important;
                color: #f8fafc !important;
            }
            .Select-menu-outer {
                background-color: #0f172a !important;
                border: 1px solid #334155 !important;
                color: #f8fafc !important;
            }
            .Select-value-label, .Select-placeholder, .Select-input > input {
                color: #f8fafc !important;
            }
            .Select--multi .Select-value {
                background-color: #1e293b !important;
                border: 1px solid #475569 !important;
                color: #f8fafc !important;
            }
            .VirtualizedSelectOption {
                background-color: #0f172a !important;
                color: #e2e8f0 !important;
            }
            .VirtualizedSelectFocusedOption {
                background-color: #1e293b !important;
                color: #ffffff !important;
            }
            .mp-grid-3 {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                gap: 16px;
            }
            .mp-grid-2 {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
                gap: 16px;
            }
            .mp-card {
                background: #162033;
                border: 1px solid #24324a;
                border-radius: 12px;
                padding: 16px 18px;
                box-shadow: 0 8px 24px rgba(2, 6, 23, 0.35);
            }
            .mp-table {
                width: 100%;
                border-collapse: collapse;
                font-size: 13px;
            }
            .mp-table th, .mp-table td {
                padding: 8px 10px;
                border-bottom: 1px solid #24324a;
                text-align: right;
            }
            .mp-table th:first-child, .mp-table td:first-child {
                text-align: left;
            }
            .mp-table th {
                color: #94a3b8;
                font-weight: 600;
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
"""

PERIOD_OPTIONS = [
    {"label": "3M", "value": "3M"},
    {"label": "6M", "value": "6M"},
    {"label": "YTD", "value": "YTD"},
    {"label": "1Y (Default)", "value": "1Y"},
]

CHART_MODE_OPTIONS = [
    {"label": "Performance (Base = 100)", "value": "base100"},
    {"label": "Relative Spread vs S&P 500 (pp)", "value": "spread"},
    {"label": "Raw Close Prices (USD)", "value": "raw"},
]

TAB_STYLE = {
    "backgroundColor": "#0f172a",
    "color": "#94a3b8",
    "border": "1px solid #24324a",
    "padding": "10px 16px",
    "fontWeight": "600",
    "borderRadius": "8px 8px 0 0",
}

TAB_SELECTED_STYLE = {
    "backgroundColor": "#1e293b",
    "color": "#f8fafc",
    "borderTop": "2px solid #ec4899",
    "borderLeft": "1px solid #334155",
    "borderRight": "1px solid #334155",
    "borderBottom": "none",
    "padding": "10px 16px",
    "fontWeight": "700",
    "borderRadius": "8px 8px 0 0",
}


def build_layout(settings: Settings) -> html.Div:
    """Construct the MarketPulse Dash layout."""
    instrument_options = [
        {
            "label": (
                f"{inst.name} ({inst.ticker}) — Benchmark"
                if inst.is_benchmark
                else f"{inst.name} ({inst.ticker})"
            ),
            "value": inst.ticker,
        }
        for inst in DEFAULT_INSTRUMENTS
    ]
    default_tickers = [inst.ticker for inst in DEFAULT_INSTRUMENTS]

    return html.Div(
        [
            # Header
            html.Header(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(
                                        "MarketPulse",
                                        style={
                                            "fontSize": "26px",
                                            "fontWeight": "800",
                                            "letterSpacing": "-0.02em",
                                            "color": "#f8fafc",
                                        },
                                    ),
                                    html.Span(
                                        "PMC",
                                        style={
                                            "marginLeft": "10px",
                                            "padding": "3px 10px",
                                            "borderRadius": "999px",
                                            "fontSize": "12px",
                                            "fontWeight": "700",
                                            "background": "linear-gradient(90deg,#ec4899,#6366f1)",
                                            "color": "#ffffff",
                                        },
                                    ),
                                ],
                                style={"display": "flex", "alignItems": "center"},
                            ),
                            html.P(
                                "Comparative Analysis of Stock Market Performance — "
                                "NVDA & TSLA vs S&P 500 (^GSPC Benchmark)",
                                style={
                                    "margin": "4px 0 0 0",
                                    "color": "#94a3b8",
                                    "fontSize": "13px",
                                },
                            ),
                        ]
                    ),
                    html.Div(
                        id="status-banner",
                        children=(
                            f"Source: {settings.data_source} | Freq: 1d | "
                            f"Version: {settings.app_version}"
                        ),
                        style={
                            "fontSize": "12px",
                            "color": "#cbd5e1",
                            "backgroundColor": "#0f172a",
                            "border": "1px solid #334155",
                            "borderRadius": "8px",
                            "padding": "8px 12px",
                            "whiteSpace": "nowrap",
                        },
                    ),
                ],
                style={
                    "display": "flex",
                    "justifyContent": "space-between",
                    "alignItems": "center",
                    "flexWrap": "wrap",
                    "gap": "12px",
                    "marginBottom": "18px",
                },
            ),
            # Controls bar
            html.Div(
                [
                    html.Div(
                        [
                            html.Label(
                                "Instruments (2 + 1 Universe)",
                                style={
                                    "fontSize": "12px",
                                    "color": "#94a3b8",
                                    "display": "block",
                                    "marginBottom": "6px",
                                },
                            ),
                            dcc.Dropdown(
                                id="ticker-dropdown",
                                options=instrument_options,
                                value=default_tickers,
                                multi=True,
                                clearable=False,
                            ),
                        ],
                        style={"flex": "2 1 320px"},
                    ),
                    html.Div(
                        [
                            html.Label(
                                "Period",
                                style={
                                    "fontSize": "12px",
                                    "color": "#94a3b8",
                                    "display": "block",
                                    "marginBottom": "6px",
                                },
                            ),
                            dcc.Dropdown(
                                id="period-selector",
                                options=PERIOD_OPTIONS,
                                value="1Y",
                                clearable=False,
                            ),
                        ],
                        style={"flex": "0.8 1 140px"},
                    ),
                    html.Div(
                        [
                            html.Label(
                                "Primary Chart View",
                                style={
                                    "fontSize": "12px",
                                    "color": "#94a3b8",
                                    "display": "block",
                                    "marginBottom": "6px",
                                },
                            ),
                            dcc.Dropdown(
                                id="chart-mode-selector",
                                options=CHART_MODE_OPTIONS,
                                value="base100",
                                clearable=False,
                            ),
                        ],
                        style={"flex": "1.2 1 220px"},
                    ),
                    html.Div(
                        [
                            html.Label(
                                "Manual Refresh",
                                style={
                                    "fontSize": "12px",
                                    "color": "#94a3b8",
                                    "display": "block",
                                    "marginBottom": "6px",
                                },
                            ),
                            html.Button(
                                "Refresh Now",
                                id="refresh-button",
                                n_clicks=0,
                                style={
                                    "width": "100%",
                                    "height": "36px",
                                    "background": "linear-gradient(90deg,#ec4899,#6366f1)",
                                    "color": "#ffffff",
                                    "border": "none",
                                    "borderRadius": "6px",
                                    "fontWeight": "600",
                                    "cursor": "pointer",
                                },
                            ),
                        ],
                        style={"flex": "0.6 1 120px"},
                    ),
                ],
                className="mp-card",
                style={
                    "display": "flex",
                    "flexWrap": "wrap",
                    "gap": "14px",
                    "alignItems": "flex-end",
                    "marginBottom": "16px",
                },
            ),
            # Error / Warning alert container (hidden when no errors)
            html.Div(id="error-banner", style={"marginBottom": "12px"}),
            # Auto-refresh timer (60 seconds)
            dcc.Interval(id="refresh-interval", interval=60_000, n_intervals=0),
            # Navigation Tabs
            dcc.Tabs(
                id="main-tabs",
                value="tab-dashboard",
                children=[
                    dcc.Tab(
                        label="Dashboard",
                        value="tab-dashboard",
                        style=TAB_STYLE,
                        selected_style=TAB_SELECTED_STYLE,
                        children=[
                            html.Div(
                                [
                                    html.Div(
                                        dcc.Graph(
                                            id="price-chart",
                                            config={"displayModeBar": True},
                                        ),
                                        className="mp-card",
                                        style={"marginBottom": "16px"},
                                    ),
                                    html.Div(id="kpi-cards-container"),
                                ],
                                style={"paddingTop": "16px"},
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Analytics & Risk",
                        value="tab-analytics",
                        style=TAB_STYLE,
                        selected_style=TAB_SELECTED_STYLE,
                        children=[
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Div(
                                                dcc.Graph(id="spread-chart"),
                                                className="mp-card",
                                            ),
                                            html.Div(
                                                dcc.Graph(id="drawdown-chart"),
                                                className="mp-card",
                                            ),
                                        ],
                                        className="mp-grid-2",
                                        style={"marginBottom": "16px"},
                                    ),
                                    html.Div(
                                        [
                                            html.Div(
                                                dcc.Graph(id="rolling-vol-chart"),
                                                className="mp-card",
                                            ),
                                            html.Div(
                                                dcc.Graph(id="correlation-chart"),
                                                className="mp-card",
                                            ),
                                        ],
                                        className="mp-grid-2",
                                    ),
                                ],
                                style={"paddingTop": "16px"},
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Data",
                        value="tab-data",
                        style=TAB_STYLE,
                        selected_style=TAB_SELECTED_STYLE,
                        children=[
                            html.Div(
                                id="data-table-container",
                                className="mp-card",
                                style={"marginTop": "16px"},
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="About",
                        value="tab-about",
                        style=TAB_STYLE,
                        selected_style=TAB_SELECTED_STYLE,
                        children=[
                            html.Div(
                                [
                                    html.H3(
                                        "MarketPulse — ESILV MSc Financial Engineering (Team PMC)",
                                        style={"marginTop": "0", "color": "#f8fafc"},
                                    ),
                                    html.P(
                                        "3-layer architecture separating Data Acquisition "
                                        "(PriceSource Protocol, Bloomberg BLPAPI, Yahoo Finance "
                                        "fallback, atomic Parquet cache), Risk Analytics "
                                        "(Base 100, relative spreads vs S&P 500, annualised vol, "
                                        "Sharpe, drawdown, VaR 95%/99%, correlation), and Dash UI."
                                    ),
                                    html.Ul(
                                        [
                                            html.Li(
                                                "Universe (2 + 1): NVIDIA (NVDA), Tesla (TSLA), "
                                                "Benchmark S&P 500 (^GSPC)."
                                            ),
                                            html.Li(
                                                "Frequency & Alignment: Daily (1d) inner-join on "
                                                "common US trading dates; 252 trading days/year."
                                            ),
                                            html.Li(
                                                "Team PMC: Paul (Infra/CI/Linux), Camil (Data), "
                                                "Maxence (Analytics/App)."
                                            ),
                                        ],
                                        style={"color": "#cbd5e1", "lineHeight": "1.7"},
                                    ),
                                ],
                                className="mp-card",
                                style={"marginTop": "16px"},
                            )
                        ],
                    ),
                ],
                style={"marginBottom": "4px"},
            ),
        ],
        style={"maxWidth": "1280px", "margin": "0 auto", "padding": "20px 22px 40px 22px"},
    )
