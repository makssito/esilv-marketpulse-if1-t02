# MarketPulse — Market Monitor PMC (`v1.0.0`)

Final project for **ESILV MSc in Financial Engineering — Linux, Git & Python** (Steve ELANGA, 2026–2027).

- **Team PMC**: Paul (`Poloigout`), Camil (`camilchentouf`), Maxence (`makssito`, *Référent*)
- **Market Universe (`2 + 1`)**: **NVIDIA** (`NVDA` / `NVDA US Equity`), **Tesla** (`TSLA` / `TSLA US Equity`), and shared benchmark **S&P 500** (`^GSPC` / `SPX Index`) over a 1-year daily (`1d`) window aligned on common trading dates.
- **Project Scope & Roadmap**: see [docs/PROJECT_SCOPE.md](docs/PROJECT_SCOPE.md) and [ACTION_PLAN.md](ACTION_PLAN.md).

A production-ready **Dash** market monitor that acquires financial time-series data through a unified `PriceSource` interface (Bloomberg `BLPAPI` + Yahoo Finance fallback + atomic local Parquet cache), computes comparative and risk analytics, auto-refreshes every 60 seconds, and runs cleanly on Linux via `./scripts/run.sh`, `systemd`, or Docker.

---

## Features

- **Unified Data Layer (`src/market_monitor/data/`)**
  - `PriceSource` Protocol with `FallbackSource` (`yfinance`, exponential retry via `tenacity`) and `BloombergSource` (`blpapi` with lazy import so CI/Linux run cleanly without a Bloomberg Terminal).
  - `ParquetCache` with atomic `.tmp` → `.parquet` writes and `CachedPriceSource` graceful degradation on upstream failures.
  - `fetch_universe` / `align_close_prices` aligning all 3 series (`NVDA`, `TSLA`, `^GSPC`) via inner join on common US trading dates.
- **Analytics & Risk Engine (`src/market_monitor/analytics/`)**
  - Base-100 normalization (starting strictly at `100.0`), simple & cumulative returns, relative performance spread vs S&P 500 (percentage points).
  - Annualised volatility (`252d`), rolling 21-day volatility, drawdown & max drawdown, Sharpe ratio, historical daily VaR (`95%` & `99%`), Pearson correlation matrix, rolling 63-day correlation, and portfolio return/volatility algebra.
- **Interactive Dash Dashboard (`src/market_monitor/app/`)**
  - **Dashboard tab**: Base-100 comparison / Relative spread vs S&P 500 / Raw close price chart + 3 KPI summary panels (Performance & Spread, Volatility & Drawdown, Sharpe & VaR).
  - **Analytics & Risk tab**: Relative spread vs S&P 500, Historical Drawdown, Rolling 21D Volatility, and Daily Return Correlation Heatmap.
  - **Data & About tabs**: Latest 15 aligned daily observations (close & Base 100) + architecture summary.
  - **Resilience & Observability**: 60s `dcc.Interval` auto-refresh backed by an in-memory TTL cache + Parquet cache, explicit non-crashing error banners on outages, and `GET /health` JSON health check.

---

## Architecture (3 Layers)

```text
esilv-marketpulse-if1-t02/
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       ├── ci.yml                # Ruff lint + format check -> Pytest
│       └── release.yml           # Tag-gated (v*.*.*) GitHub Release (needs: ci)
├── deploy/
│   ├── market-monitor.service    # Production Linux systemd unit
│   └── update.sh                 # Pull-model Docker update helper
├── docs/
│   └── PROJECT_SCOPE.md          # Complete project specification (V2.0)
├── scripts/
│   ├── run.sh                    # One-command Linux bootstrap, test & Gunicorn launch
│   ├── check.sh                  # Ruff + Pytest + /health verification script
│   └── release.sh                # Safe SemVer annotated tag helper
├── src/market_monitor/
│   ├── config.py                 # Environment settings & structured logging
│   ├── data/                     # Layer 1: PriceSource, Bloomberg, Fallback, Parquet cache, 2+1 alignment
│   ├── analytics/                # Layer 2: Base 100, spreads vs S&P 500, vol, drawdown, Sharpe, VaR, corr
│   └── app/                      # Layer 3: Dash layout, Plotly charts, reactive callbacks, /health & Gunicorn
├── tests/                        # Offline deterministic Pytest suite (74 tests)
├── Dockerfile                    # Reproducible python:3.12-slim container with /health HEALTHCHECK
├── docker-compose.yml            # Container runner on port 8050
├── pyproject.toml                # Package metadata (v1.0.0), Ruff & Pytest configuration
├── requirements.txt              # Pinned dependencies
└── .env.example                  # Environment variable contract (never commit .env!)
```

---

## Quickstart

### On a Clean Linux / WSL Box (One Command)

```bash
git clone https://github.com/makssito/esilv-marketpulse-if1-t02.git
cd esilv-marketpulse-if1-t02
./scripts/run.sh
```

`./scripts/run.sh` creates `.venv`, installs pinned dependencies from `requirements.txt`, runs `pytest -q`, and starts Gunicorn on **`http://localhost:8050`** (no `.env` or secret required to run with default Yahoo Finance fallback; copy `.env.example` to `.env` if you want to customize `DATA_SOURCE=bloomberg`, ports, or cache paths).

### Verification & Health Check

```bash
./scripts/check.sh
# Or probe the running server:
curl http://localhost:8050/health
```

### With Docker Compose

```bash
docker compose up -d --build
```

### Local Development (Linux / macOS / Windows)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Lint, format check & tests
ruff check . && ruff format --check .
pytest -q

# Run dev server
PYTHONPATH=src python -m market_monitor.app.main
```

---

## Configuration (`.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `DATA_SOURCE` | `fallback` | `fallback` (Yahoo Finance) or `bloomberg` (`blpapi`) |
| `BLOOMBERG_HOST` | `localhost` | Bloomberg Desktop/Server API host |
| `BLOOMBERG_PORT` | `8194` | Bloomberg API port |
| `CACHE_DIR` | `data/cache` | Local atomic Parquet cache directory |
| `APP_HOST` | `0.0.0.0` | Bind address for Dash / Gunicorn |
| `APP_PORT` | `8050` | HTTP port |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `APP_VERSION` | `1.0.0` | Displayed in the UI banner and `/health` JSON |

---

## Git Workflow & Release (`v1.0.0`)

We follow **GitHub Flow with a protected `main` branch**:

1. **Never push directly to `main`.** Branch from `main` (`feat/...`, `fix/...`, `docs/...`, `chore/...`).
2. **Atomic, imperative commits** and focused Pull Requests with CI (`lint` + `test`) passing before merge.
3. **Zero secrets or raw market data files** committed (`.env`, `.parquet`, `data/` are gitignored).
4. **Release tagging**: `./scripts/release.sh v1.0.0 && git push origin v1.0.0` triggers `.github/workflows/release.yml` (gated on CI).
