"""Minimal Dash application entry point (Phase 0 skeleton).

Exposes `app` and `server` so Gunicorn can serve `market_monitor.app.main:server`.
"""

from __future__ import annotations

import logging

from dash import Dash, dcc, html
from flask import Response, jsonify

from market_monitor.config import Settings, configure_logging
from market_monitor.data.schema import DEFAULT_INSTRUMENTS

settings = Settings()
configure_logging(settings.log_level)
log = logging.getLogger(__name__)


def create_app() -> Dash:
    """Build and configure the Dash application instance."""
    dash_app = Dash(__name__, title="Market Monitor PMC")
    options = [
        {"label": f"{inst.name} ({inst.ticker})", "value": inst.ticker}
        for inst in DEFAULT_INSTRUMENTS
    ]

    dash_app.layout = html.Div(
        [
            html.H1("Market Monitor — PMC"),
            html.P(
                f"Version: {settings.app_version} | Source: {settings.data_source} "
                "(Project skeleton — full dashboard coming in Phase 2)"
            ),
            dcc.Dropdown(
                id="ticker-dropdown",
                options=options,
                value=DEFAULT_INSTRUMENTS[0].ticker,
                clearable=False,
            ),
            dcc.Interval(id="refresh-interval", interval=60_000, n_intervals=0),
            dcc.Graph(id="price-chart"),
        ],
        style={"maxWidth": "1100px", "margin": "2rem auto", "fontFamily": "sans-serif"},
    )

    @dash_app.server.route("/health")
    def health() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "status": "ok",
                    "version": settings.app_version,
                    "data_source": settings.data_source,
                }
            ),
            200,
        )

    return dash_app


app = create_app()
server = app.server


if __name__ == "__main__":
    log.info("Starting development server on %s:%d", settings.app_host, settings.app_port)
    app.run(host=settings.app_host, port=settings.app_port, debug=False)
