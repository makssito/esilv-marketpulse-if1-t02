"""Factory helper to instantiate the configured PriceSource."""

from __future__ import annotations

from market_monitor.config import Settings
from market_monitor.data.cache import CachedPriceSource, ParquetCache
from market_monitor.data.source import BloombergSource, FallbackSource, PriceSource


def build_price_source(
    settings: Settings | None = None,
    *,
    use_cache: bool = True,
    ttl_seconds: float = 3600.0,
) -> PriceSource:
    """Build a PriceSource from runtime Settings (`DATA_SOURCE=fallback|bloomberg`).

    When `use_cache=True`, wraps the upstream provider in `CachedPriceSource` backed
    by `ParquetCache(settings.cache_dir)`.
    """
    cfg = settings or Settings()
    mode = cfg.data_source.strip().lower()

    source: PriceSource
    if mode == "fallback":
        source = FallbackSource()
    elif mode == "bloomberg":
        source = BloombergSource(host=cfg.bloomberg_host, port=cfg.bloomberg_port)
    else:
        raise ValueError(
            f"Unsupported DATA_SOURCE={cfg.data_source!r}; expected 'fallback' or 'bloomberg'."
        )

    if use_cache:
        return CachedPriceSource(source, ParquetCache(cfg.cache_dir), ttl_seconds=ttl_seconds)
    return source
