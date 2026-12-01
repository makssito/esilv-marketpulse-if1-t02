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
    Instrument(ticker="NVDA", bloomberg_ticker="NVDA US Equity", name="NVIDIA Corp."),
    Instrument(ticker="TSLA", bloomberg_ticker="TSLA US Equity", name="Tesla Inc."),
)
