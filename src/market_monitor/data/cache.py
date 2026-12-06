"""Disk-backed Parquet cache with atomic writes (.tmp -> rename)."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)


class ParquetCache:
    """Stores per-ticker price DataFrames as compressed Parquet files."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir

    def _path_for(self, ticker: str) -> Path:
        safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in ticker)
        return self.cache_dir / f"{safe_name}.parquet"

    def save(self, ticker: str, df: pd.DataFrame) -> Path:
        """Atomically write DataFrame to Parquet via a .tmp file."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        target = self._path_for(ticker)
        tmp_path = target.with_suffix(".parquet.tmp")
        df.to_parquet(tmp_path)
        tmp_path.replace(target)
        log.debug("Cached %d rows for %s at %s", len(df), ticker, target)
        return target

    def load(self, ticker: str) -> pd.DataFrame | None:
        """Load cached DataFrame if present, else return None."""
        target = self._path_for(ticker)
        if not target.exists():
            return None
        return pd.read_parquet(target)
