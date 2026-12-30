"""Application configuration and logging setup."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    data_source: str = os.getenv("DATA_SOURCE", "fallback")
    bloomberg_host: str = os.getenv("BLOOMBERG_HOST", "localhost")
    bloomberg_port: int = int(os.getenv("BLOOMBERG_PORT", "8194"))
    cache_dir: Path = Path(os.getenv("CACHE_DIR", "data/cache"))
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8050"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")


def configure_logging(level: str = "INFO") -> None:
    """Configure structured standard-library logging for server/container execution."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
