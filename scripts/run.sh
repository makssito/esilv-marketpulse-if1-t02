#!/usr/bin/env bash
set -euo pipefail

# Move to project root regardless of where the script is invoked from
cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR=".venv"

if [ ! -d "$VENV_DIR" ]; then
  echo "[run.sh] Creating virtual environment in $VENV_DIR..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "[run.sh] Installing pinned dependencies..."
pip install -q -r requirements.txt

echo "[run.sh] Running test suite..."
pytest -q

mkdir -p logs data/cache

export PYTHONPATH="src"
HOST="${APP_HOST:-0.0.0.0}"
PORT="${APP_PORT:-8050}"

echo "[run.sh] Starting Market Monitor PMC on http://${HOST}:${PORT} ..."
exec gunicorn --bind "${HOST}:${PORT}" --workers 2 market_monitor.app.main:server
