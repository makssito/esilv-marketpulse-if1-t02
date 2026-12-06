"""Unified PriceSource protocol with Bloomberg and Fallback implementations."""

from __future__ import annotations

import logging
from datetime import date
from typing import Protocol

import pandas as pd

log = logging.getLogger(__name__)


class SourceError(RuntimeError):
    """Raised when a market data source fails to fetch or validate data."""


class PriceSource(Protocol):
    """Contract implemented by all market data providers."""

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Return historical OHLCV data indexed by DatetimeIndex (UTC/naive daily dates)."""
        ...


class BloombergSource:
    """Bloomberg BLPAPI price source (skeleton — to be implemented in Phase 1)."""

    def __init__(self, host: str = "localhost", port: int = 8194) -> None:
        self.host = host
        self.port = port

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Fetch historical PX_LAST / OHLCV via blpapi HistoricalDataRequest."""
        raise NotImplementedError(
            "BloombergSource.history will be implemented in Phase 1 (Data Layer PR)."
        )


class FallbackSource:
    """Open-web / yfinance / CSV fallback price source (skeleton — Phase 1)."""

    def history(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Fetch historical OHLCV without a Bloomberg Terminal."""
        raise NotImplementedError(
            "FallbackSource.history will be implemented in Phase 1 (Data Layer PR)."
        )
