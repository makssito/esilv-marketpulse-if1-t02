#!/usr/bin/env bash
set -euo pipefail

# One-command Linux quality, test, and /health verification script
cd "$(dirname "$0")/.."

if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
fi

echo "[check.sh] Running ruff lint & format checks..."
ruff check .
ruff format --check .

echo "[check.sh] Running pytest suite..."
pytest -q

echo "[check.sh] Probing /health endpoint via Flask test client..."
PYTHONPATH=src python3 -c "
from market_monitor.app.main import server
resp = server.test_client().get('/health')
assert resp.status_code == 200, f'Unexpected status: {resp.status_code}'
print('[check.sh] /health OK:', resp.get_json())
"
