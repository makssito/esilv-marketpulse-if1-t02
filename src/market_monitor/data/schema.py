"""Data contracts and domain models for market data."""

from __future__ import annotations

from dataclasses import dataclass

PRICE_COLUMNS: tuple[str, ...] = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class Instrument:
    """Immutable descriptor of a tracked financial instrument."""

    ticker: str
    bloomberg_ticker: str
    name: str
    asset_class: str = "Equity"
    currency: str = "USD"


DEFAULT_INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument(ticker="AAPL", bloomberg_ticker="AAPL US Equity", name="Apple Inc."),
    Instrument(ticker="MSFT", bloomberg_ticker="MSFT US Equity", name="Microsoft Corp."),
    Instrument(
        ticker="^GSPC",
        bloomberg_ticker="SPX Index",
        name="S&P 500 Index",
        asset_class="Index",
    ),
    Instrument(
        ticker="EURUSD=X",
        bloomberg_ticker="EUR Curncy",
        name="EUR/USD",
        asset_class="FX",
        currency="USD",
    ),
)
