#!/usr/bin/env bash
set -euo pipefail

# Safe SemVer annotated tag helper for main releases (e.g. ./scripts/release.sh v1.0.0)
cd "$(dirname "$0")/.."

VERSION="${1:-}"
if [[ ! "$VERSION" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Usage: $0 vMAJOR.MINOR.PATCH (e.g. $0 v1.0.0)" >&2
  exit 1
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$BRANCH" != "main" ]; then
  echo "Error: releases must be tagged from 'main' (current branch: $BRANCH)" >&2
  exit 1
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "Error: working tree is not clean. Commit or stash changes before tagging." >&2
  exit 1
fi

if git rev-parse "$VERSION" >/dev/null 2>&1; then
  echo "Error: tag '$VERSION' already exists." >&2
  exit 1
fi

if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
fi

echo "[release.sh] Running lint and test checks before tagging..."
ruff check .
ruff format --check .
pytest -q

git tag -a "$VERSION" -m "Release $VERSION: MarketPulse PMC"
echo "[release.sh] Created annotated tag $VERSION."
echo "[release.sh] Push it when ready with: git push origin $VERSION"
