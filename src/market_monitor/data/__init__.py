"""Data acquisition, schema contract, factory, universe alignment, and Parquet cache."""

from market_monitor.data.cache import CachedPriceSource, ParquetCache
from market_monitor.data.factory import build_price_source
from market_monitor.data.schema import (
    BENCHMARK_INSTRUMENT,
    DEFAULT_FREQUENCY,
    DEFAULT_INSTRUMENTS,
    DEFAULT_LOOKBACK_DAYS,
    PRICE_COLUMNS,
    Instrument,
    SourceError,
    normalize_price_frame,
)
from market_monitor.data.source import (
    BloombergSource,
    FallbackSource,
    PriceSource,
    resolve_bloomberg_security,
)
from market_monitor.data.universe import (
    align_close_prices,
    default_date_window,
    fetch_universe,
)

__all__ = [
    "BENCHMARK_INSTRUMENT",
    "BloombergSource",
    "CachedPriceSource",
    "DEFAULT_FREQUENCY",
    "DEFAULT_INSTRUMENTS",
    "DEFAULT_LOOKBACK_DAYS",
    "FallbackSource",
    "Instrument",
    "PRICE_COLUMNS",
    "ParquetCache",
    "PriceSource",
    "SourceError",
    "align_close_prices",
    "build_price_source",
    "default_date_window",
    "fetch_universe",
    "normalize_price_frame",
    "resolve_bloomberg_security",
]
