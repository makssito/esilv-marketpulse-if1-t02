"""Tests for Linux deployment artefacts, shell scripts, and /health endpoint."""

from __future__ import annotations

from pathlib import Path

import pytest

from market_monitor.app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_health_endpoint_returns_ok_json() -> None:
    dash_app = create_app()
    client = dash_app.server.test_client()

    resp = client.get("/health")
    assert resp.status_code == 200

    payload = resp.get_json()
    assert payload is not None
    assert payload["status"] == "ok"
    assert "version" in payload
    assert "data_source" in payload


@pytest.mark.parametrize(
    "script_relpath",
    [
        "scripts/run.sh",
        "scripts/check.sh",
        "deploy/update.sh",
    ],
)
def test_linux_shell_scripts_have_safe_header_and_lf_endings(script_relpath: str) -> None:
    path = REPO_ROOT / script_relpath
    raw = path.read_bytes()

    assert b"\r\n" not in raw, f"{script_relpath} must use LF line endings for Linux"
    text = raw.decode("utf-8")
    lines = text.splitlines()
    assert lines[0] == "#!/usr/bin/env bash"
    assert "set -euo pipefail" in text


def test_systemd_unit_and_dockerfile_healthcheck() -> None:
    unit = (REPO_ROOT / "deploy/market-monitor.service").read_text(encoding="utf-8")
    assert "User=svc-dash" in unit
    assert "Restart=always" in unit
    assert "gunicorn" in unit
    assert "market_monitor.app.main:server" in unit

    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "HEALTHCHECK" in dockerfile
    assert "/health" in dockerfile
