"""MarketPulse Dash application entry point.

Exposes `app` and `server` so Gunicorn can serve `market_monitor.app.main:server`.
"""

from __future__ import annotations

import logging

from dash import Dash
from flask import Response, jsonify

from market_monitor.app.callbacks import register_callbacks
from market_monitor.app.layout import INDEX_STRING, build_layout
from market_monitor.config import Settings, configure_logging
from market_monitor.data.factory import build_price_source
from market_monitor.data.source import PriceSource

settings = Settings()
configure_logging(settings.log_level)
log = logging.getLogger(__name__)


def create_app(
    app_settings: Settings | None = None,
    price_source: PriceSource | None = None,
) -> Dash:
    """Build and configure the MarketPulse Dash application instance."""
    cfg = app_settings or settings
    source = price_source or build_price_source(cfg)

    dash_app = Dash(__name__, title="MarketPulse — PMC")
    dash_app.index_string = INDEX_STRING
    dash_app.layout = build_layout(cfg)

    register_callbacks(dash_app, source=source, settings=cfg)

    @dash_app.server.route("/health")
    def health() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "status": "ok",
                    "version": cfg.app_version,
                    "data_source": cfg.data_source,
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
