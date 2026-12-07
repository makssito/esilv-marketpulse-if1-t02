# Market Monitor — PMC

Final project for **ESILV MSc in Financial Engineering — Linux, Git & Python** (Steve ELANGA, 2026–2027).

**Team PMC**: Paul, Camil, Maxence *(Référent : Maxence)*
**Market Universe (`2 + 1`)**: NVIDIA (`NVDA` / `NVDA US Equity`), Tesla (`TSLA` / `TSLA US Equity`), and shared benchmark **S&P 500** (`^GSPC` / `SPX Index`) over a 1-year daily window.
**Project Scope**: see [docs/PROJECT_SCOPE.md](docs/PROJECT_SCOPE.md) and [ACTION_PLAN.md](ACTION_PLAN.md).

A production-ready **Dash** market monitor that acquires financial time-series data through a unified `PriceSource` interface (Bloomberg `BLPAPI` + open-web fallback + local Parquet cache), computes risk analytics, auto-refreshes, and runs cleanly on Linux via `scripts/run.sh` or Docker.

---

## Architecture (3 Layers)

```text
Python_Project_PMC/
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # Ruff lint + format check -> Pytest
├── scripts/
│   └── run.sh                  # One-command Linux bootstrap, test & Gunicorn launch
├── src/market_monitor/
│   ├── config.py               # Environment settings & structured logging
│   ├── data/                   # Layer 1: PriceSource protocol, Bloomberg, Fallback, Parquet cache
│   ├── analytics/              # Layer 2: Returns, volatility, drawdown, Sharpe, VaR, correlation
│   └── app/                    # Layer 3: Dash layout, reactive callbacks & Gunicorn server
├── tests/                      # Pytest unit & smoke test suite
├── Dockerfile                  # Reproducible python:3.12-slim container image
├── docker-compose.yml          # Local / server container runner (port 8050)
├── pyproject.toml              # Ruff & Pytest configuration
├── requirements.txt            # Pinned dependencies
├── .env.example                # Environment variable contract (never commit .env!)
└── ACTION_PLAN.md              # Team roadmap, role ownership & PR checklist
```

---

## Quickstart

### On Linux / WSL (Course Requirement)

```bash
git clone https://github.com/makssito/esilv-marketpulse-if1-t02.git
cd esilv-marketpulse-if1-t02
cp .env.example .env
chmod +x scripts/run.sh
./scripts/run.sh
```

The dashboard will be available at `http://localhost:8050`.

### With Docker Compose

```bash
docker compose up -d --build
```

### Local Development (Windows / Linux / macOS)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Lint & format check
ruff check . && ruff format --check .

# Run tests
pytest -q

# Run dev server
PYTHONPATH=src python -m market_monitor.app.main
```

---

## Git Workflow & Rules

We follow **GitHub Flow with a protected `main` branch**:

1. **Never push directly to `main`.** Always branch from `main` (`feat/...`, `fix/...`, `test/...`, `chore/...`).
2. **Atomic, imperative commits** (< 50 chars subject; body explains *why*).
3. **Small Pull Requests** (< 400 lines), at least **1 teammate approval**, and **green CI** (`lint` + `test`) required before merge.
4. **Zero secrets or bulk/licensed data** in the repository (`.env`, API keys, `.parquet`, `data/raw/` are gitignored).
5. **Final delivery** tagged with an annotated semantic version tag `v1.0.0`.

See [ACTION_PLAN.md](ACTION_PLAN.md) for the full team roadmap and task breakdown.
