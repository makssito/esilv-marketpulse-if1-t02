"""Tests for the SemVer release workflow and tag helper script."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_release_workflow_gates_on_ci_with_minimal_permissions() -> None:
    workflow = (REPO_ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")

    assert 'tags:\n      - "v*.*.*"' in workflow
    assert "uses: ./.github/workflows/ci.yml" in workflow
    assert "needs: ci" in workflow
    assert "contents: write" in workflow
    assert "${{ github.token }}" in workflow
    assert "gh release create" in workflow


def test_release_script_has_safety_guards_and_lf_endings() -> None:
    path = REPO_ROOT / "scripts/release.sh"
    raw = path.read_bytes()

    assert b"\r\n" not in raw, "scripts/release.sh must use LF line endings for Linux"
    text = raw.decode("utf-8")
    assert text.splitlines()[0] == "#!/usr/bin/env bash"
    assert "set -euo pipefail" in text
    assert 'if [ "$BRANCH" != "main" ]' in text
    assert 'git tag -a "$VERSION"' in text
