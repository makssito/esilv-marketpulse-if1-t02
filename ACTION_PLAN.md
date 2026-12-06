# Action Plan — Market Monitor PMC (Paul, Camil, Maxence)

Ce plan d'action structure la réalisation du projet final **Market Monitor** (centré sur les deux actifs **NVIDIA — `NVDA` / `NVDA US Equity`** et **Tesla — `TSLA` / `TSLA US Equity`**) jusqu'au tag **`v1.0.0`**, en respectant l'ensemble des critères de notation et bonnes pratiques du cours *Linux, Git & Python*.

---

## 1. Critères de notation & cibles

| Critère | Poids | Exigence du cours | Notre cible |
| --- | :---: | --- | --- |
| **It runs** | **25 %** | Clone, un seul script (`scripts/run.sh`), dashboard opérationnel sur Linux propre | `./scripts/run.sh` (venv + deps + pytest + gunicorn) + Docker + service `systemd` |
| **Data layer** | **20 %** | Une interface unique (`PriceSource`), version Bloomberg écrite, fallback, cache | `PriceSource` Protocol, `BloombergSource` (`blpapi`), `FallbackSource` (`yfinance`/REST + retry/timeout), `ParquetCache` atomique |
| **Git practice** | **20 %** | Commits propres, PRs, reviews, CI verte, tag `v1.0.0` | GitHub Flow, `main` protégé, PRs < 400 lignes, cross-reviews systématiques, CI Ruff+Pytest, tag annoté `v1.0.0` |
| **Analytics** | **15 %** | Calculs corrects et testés | Rendements, volatilité annualisée & glissante, drawdown, Sharpe, VaR historique (95%/99%), matrice & corrélation glissante + tests `pytest` complets |
| **Application & UX** | **10 %** | Utilisable, sans crash, auto-refresh | Dash multi-instruments, KPIs de risque, graphiques interactifs, `dcc.Interval` + cache, gestion propre des erreurs |
| **Demo & defence** | **10 %** | Expliquer son propre code | Chacun maîtrise son module + l'architecture globale et sait expliquer ses PRs |

---

## 2. Répartition des rôles (équipe de 3)

Architecture en **3 couches indépendantes** (*Acquire / Compute / Display*), permettant de travailler en parallèle sur des branches distinctes sans conflits. *(Les rôles ci-dessous sont une proposition modifiable entre vous avant la Phase 1.)*

| Membre | Couche principale (Lead) | Responsabilités clés | Reviewer privilégié |
| --- | --- | --- | --- |
| **Paul** | **Infra, Git/CI, Linux & Déploiement** (+ App intégration) | Protection `main`, CI/CD, `scripts/run.sh`, Docker, `systemd`, intégration finale & release `v1.0.0` | Review Data & Analytics |
| **Camil** | **Couche Data (`src/market_monitor/data/`)** | `PriceSource` Protocol, `FallbackSource` (retry/timeout/validation), `BloombergSource` (`blpapi`), `ParquetCache` atomique, tests mockés | Review App & Analytics |
| **Maxence** | **Couche Analytics & UX (`analytics/` + `app/`)** | Métriques de risque (vol, drawdown, Sharpe, VaR, corrélation), tests `pytest` (fixtures & `parametrize`), layout Dash & callbacks | Review Data & Infra |

> **Règle d'or :** chaque PR doit être relue et approuvée par **au moins 1 coéquipier** (idéalement les 2 pour les PRs structurantes) en utilisant la checklist du template `.github/PULL_REQUEST_TEMPLATE.md`.

---

## 3. Configuration GitHub à faire dès le merge de cette PR

À activer dans **GitHub → Settings → Branches → Add branch protection rule** sur `main` :

1. **Branch name pattern** : `main`
2. Cocher **Require a pull request before merging** → **Require approvals: 1**
3. Cocher **Require status checks to pass before merging** → sélectionner `lint` et `test`
4. Cocher **Do not allow bypassing the above settings** (recommandé)
5. Optionnel : activer **Squash and merge** par défaut pour un historique `main` linéaire et lisible.

---

## 4. Feuille de route par phases (jusqu'à `v1.0.0`)

### Phase 0 — Initialisation du dépôt *(PR actuelle : `chore/init-project-skeleton`)*
- [x] Arborescence 3 couches (`src/market_monitor/{data,analytics,app}`, `tests/`, `scripts/`)
- [x] Configuration `.gitignore`, `.gitattributes`, `.env.example`, `pyproject.toml` (Ruff + Pytest), `requirements.txt`
- [x] CI GitHub Actions (`.github/workflows/ci.yml` : `lint` → `test`) & `.github/PULL_REQUEST_TEMPLATE.md`
- [x] `scripts/run.sh`, `Dockerfile`, `docker-compose.yml`
- [x] `README.md` et `ACTION_PLAN.md`
- [x] Smoke tests initiaux (`tests/test_smoke.py`) pour valider la CI verte dès le premier merge
- [ ] **Action équipe** : relire et merger cette PR, puis activer la protection de branche sur `main`.

---

### Phase 1 — Développement parallèle des 3 briques cœur

#### PR 1A — Data Layer : Fallback + Cache Parquet (`feat/data-fallback-cache`)
- **Owner** : Camil
- Implémenter `FallbackSource.history(ticker, start, end)` (ex. `yfinance` avec validation des colonnes, `DatetimeIndex` trié, gestion des jours fériés / trous, retry `tenacity` sur erreurs transitoires, jamais sur 404).
- Implémenter une classe `CachedPriceSource` (wrapper autour de `PriceSource` + `ParquetCache`) : lecture disque si cache frais, écriture atomique `.tmp` → `.parquet`, dégradation gracieuse vers le cache avec `logging.warning` si le fetch échoue (`SourceError`).
- Ajouter `tests/test_data.py` avec mocks (aucun appel réseau requis en CI) testant : schéma valide, payload invalide → `SourceError`, hit/miss cache, fallback sur erreur réseau.

#### PR 1B — Data Layer : Implémentation Bloomberg (`feat/data-bloomberg-source`)
- **Owner** : Camil
- Implémenter `BloombergSource` respectant strictement `PriceSource` (`SessionOptions`, `setServerHost`/`setServerPort`, `//blp/refdata`, `HistoricalDataRequest`, boucle `nextEvent()`, mapping `PX_LAST`/`PX_OPEN`/`PX_HIGH`/`PX_LOW`/`PX_VOLUME` vers notre schéma).
- Import paresseux (`import blpapi` dans la méthode ou guard propre) pour que le projet tourne et passe la CI sans Terminal Bloomberg installé.
- Ajouter une factory `build_price_source(settings)` sélectionnant `BloombergSource` ou `FallbackSource` selon `DATA_SOURCE` dans `.env`.
- Tests unitaires avec `blpapi` mocké.

#### PR 1C — Analytics & Risk Engine (`feat/analytics-risk-metrics`)
- **Owner** : Maxence
- Compléter `src/market_monitor/analytics/risk.py` avec fonctions pures, typées et documentées (unités + hypothèses explicites) :
  - `simple_returns`, `cumulative_returns`
  - `annualised_vol`, `rolling_vol(returns, window=21)`
  - `drawdown`, `max_drawdown`
  - `sharpe_ratio`, `var_historical(returns, level=0.95/0.99)`
  - `correlation_matrix(returns_df)`, `rolling_correlation(s1, s2, window=63)`
  - `portfolio_returns` & `portfolio_vol` (algèbre NumPy `R @ w`, `sqrt(w @ cov @ w) * sqrt(252)`)
- Ajouter `tests/test_analytics.py` : fixtures partagées, `@pytest.mark.parametrize`, vérification sur valeurs connues, cas limites (série constante, série vide / trop courte, NaNs).

---

### Phase 2 — Dashboard Dash & Expérience Utilisateur

#### PR 2A — Layout Dash, Graphiques & KPIs (`feat/dash-dashboard-ui`)
- **Owner** : Maxence (avec support Paul)
- Construire l'interface dans `src/market_monitor/app/` (séparer `layout.py`, `callbacks.py`, `main.py` — callbacks fins, logique dans `data/` et `analytics/`).
- Fonctionnalités attendues :
  - Sélecteur d'instruments (multi-sélection possible pour comparaison & corrélation) + période (3M, 6M, 1Y, YTD).
  - Cartes KPI : Dernier prix, Rendement période, Volatilité annualisée, Max Drawdown, Sharpe, VaR 95% / 99%.
  - Graphiques Plotly : Courbe de prix (ou performance base 100), Drawdown, Volatilité glissante 21j, Heatmap de corrélation.
  - Bandeau d'état discret : source active (`fallback` / `bloomberg` / `cache`), horodatage du dernier rafraîchissement, version (`APP_VERSION`).

#### PR 2B — Auto-Refresh & Résilience (`feat/dash-auto-refresh-cache`)
- **Owner** : Paul / Maxence
- Brancher `dcc.Interval` (ex. 60 s) avec `Input("refresh-interval", "n_intervals")` et `State` pour les sélecteurs afin de ne pas surcharger la source.
- Cache mémoire (`functools.lru_cache` / TTL court) partagé entre utilisateurs.
- Gestion propre des erreurs côté UI (message clair si un ticker échoue, jamais de crash silencieux).
- Tests de callbacks (`tests/test_app.py`).

---

### Phase 3 — Déploiement Linux, Hardening & Vérification

#### PR 3A — Déploiement Linux & Observabilité (`feat/linux-deployment-ready`)
- **Owner** : Paul
- Tester `./scripts/run.sh` de bout en bout sur un environnement Linux propre (WSL Ubuntu ou VM Linux) : `git clone` → `./scripts/run.sh` → accès `http://localhost:8050`.
- Ajouter un exemple d'unité `systemd` (`deploy/market-monitor.service`) avec `User=svc-dash`, `Restart=always`, logs vers `journalctl`.
- Ajouter un workflow de release `.github/workflows/release.yml` déclenché sur tag `v*.*.*` appelant `ci.yml` (`needs: ci`).
- Vérifier `docker build` + `docker compose up -d`.

---

### Phase 4 — Recette finale, Tag `v1.0.0` & Soutenance

- [ ] Revue complète de l'historique Git (`git log --oneline --graph --decorate`) : lisible, propre, sans secrets ni fichiers lourds.
- [ ] Vérification finale des 6 critères de la grille (slide 84) sur une machine Linux vierge.
- [ ] Création du tag annoté et push :
  ```bash
  git switch main && git pull --ff-only
  git tag -a v1.0.0 -m "Release v1.0.0: Market Monitor PMC dashboard"
  git push origin v1.0.0
  ```
- [ ] Préparation de la démo (5–10 min) :
  - **Paul** : démo `./scripts/run.sh` + CI/Git/Docker/Linux.
  - **Camil** : démonstration `PriceSource`, `BloombergSource`, fallback & cache Parquet.
  - **Maxence** : démonstration des métriques de risque, tests `pytest` & UI Dash.
