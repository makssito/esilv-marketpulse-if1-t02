# Project Scope — MarketPulse (ESILV A4 IF)

> Cahier des charges complet du projet **MarketPulse — Market Monitor PMC** (Section 7.1 du cadrage V2.0).

## 1. Équipe, référent, dépôt et statut de validation
- **Équipe** : Paul (`Poloigout`), Camil (`camilchentouf`), Maxence (`makssito`)
- **Référent** : Maxence (`makssito`)
- **Dépôt GitHub** : `https://github.com/makssito/esilv-marketpulse-if1-t02`
- **Rôles** :
  - **Paul** : Infrastructure, Git/CI-CD, Linux (`scripts/run.sh`, `scripts/check.sh`, `scripts/release.sh`), Docker, `systemd`, intégration & release `v1.0.0`.
  - **Camil** : Couche Data (`src/market_monitor/data/`) — protocole `PriceSource`, `FallbackSource` (`yfinance` + retry), `BloombergSource` (`blpapi`), `ParquetCache` atomique, alignement 2+1 et tests mockés.
  - **Maxence** : Couche Analytics (`src/market_monitor/analytics/`) & Application Dash (`src/market_monitor/app/`) — normalisation base 100, écarts vs benchmark, métriques de risque, tests `pytest`, dashboard interactif et cadrage.
- **Dates & statut de validation** :
  - **Initialisation du dépôt** : 6 décembre 2026
  - **Intégration Couche Data (`2 + 1`)** : 10 décembre 2026
  - **Validation du cahier des charges** : Validé par l'équipe PMC (décembre 2026)

## 2. Question financière et public visé
- **Question financière centrale** : *Sur un horizon glissant d'un an, comment la performance ajustée du risque et la dynamique de drawdown de deux valeurs technologiques américaines emblématiques à forte croissance — **NVIDIA (`NVDA`)** et **Tesla (`TSLA`)** — se comparent-elles au marché actions américain large représenté par le **S&P 500 (`^GSPC`)** ?*
- **Public visé** : Étudiants en ingénierie financière, analystes quantitatifs / buy-side juniors et gérants de portefeuille souhaitant un outil léger, reproductible et automatisé de suivi comparatif performance/risque.
- **Objectif décisionnel** : Mesurer si la surperformance (ou sous-performance) par rapport au benchmark compense l'excès de volatilité, le risque extrême (VaR historique 95 % / 99 %, drawdown maximal) et la dépendance au marché (matrice de corrélation).

## 3. Univers financier (2 + 1)
- **Indice de référence (benchmark)** : **S&P 500 Index** (`^GSPC` / `SPX Index`)
- **Instrument A** : **NVIDIA Corp.** (`NVDA` / `NVDA US Equity`)
- **Instrument B** : **Tesla Inc.** (`TSLA` / `TSLA US Equity`)
- **Place de cotation, source, disponibilité et justification du choix** :
  - **Cotation & devise** : `NVDA` et `TSLA` sont cotés au **NASDAQ** en **USD** ; le `S&P 500` est un indice actions US (S&P DJI) exprimé en points USD. Tous partagent le même calendrier boursier américain (NYSE/NASDAQ), évitant tout biais de change ou de décalage horaire.
  - **Source & disponibilité** : Interface unique `PriceSource` permettant de basculer sans modifier la logique métier entre **Yahoo Finance** (`DATA_SOURCE=fallback`, ouvert et gratuit, avec retry `tenacity` et cache disque Parquet atomique) et **Bloomberg BLPAPI** (`DATA_SOURCE=bloomberg`, import paresseux `blpapi`, `//blp/refdata`).
  - **Justification financière** : `NVDA` (semi-conducteurs / IA) et `TSLA` (véhicules électriques / énergie / IA embarquée) sont deux composantes majeures et très liquides du S&P 500 présentant des profils de volatilité, de corrélation et de drawdown contrastés, idéaux pour illustrer une analyse comparative face à leur indice parent.

## 4. Période, fréquence et hypothèses de données
- **Période cible** : 1 an glissant (`DEFAULT_LOOKBACK_DAYS = 365`, avec filtres interactifs `3M`, `6M`, `YTD`, `1Y` côté dashboard).
- **Fréquence** : Journalière (`DEFAULT_FREQUENCY = "1d"`), base d'annualisation de **252 jours de bourse par an**.
- **Champs de prix retenus et hypothèses d'ajustement** :
  - Contrat OHLCV canonique normalisé (`open`, `high`, `low`, `close`, `volume`), index `DatetimeIndex` naïf (UTC normalisé sans fuseau), trié et dédupliqué (`normalize_price_frame`).
  - Les analyses de rendement, base 100 et risque utilisent la colonne de clôture `close` (`PX_LAST` sous Bloomberg, `auto_adjust=False` sous `yfinance` pour cohérence de schéma OHLCV).
  - Taux sans risque par défaut `rf = 0.0` (paramétrable) dans le calcul du ratio de Sharpe.
- **Gestion des jours non cotés et dates manquantes** :
  - Les week-ends et jours fériés américains sont naturellement exclus par les sources.
  - Lors de l'agrégation multi-séries (`align_close_prices`), un **inner join** sur l'index temporel suivi d'un `dropna()` garantit que les 3 séries (`NVDA`, `TSLA`, `^GSPC`) sont strictement alignées sur leurs **dates communes de cotation**.
  - En cas de panne réseau temporaire, `CachedPriceSource` dégrade gracieusement vers le dernier cache Parquet valide avec un avertissement dans les logs ; en l'absence totale de données, une erreur `SourceError` est remontée proprement jusqu'à l'UI.

## 5. KPI, graphiques et interactions Dash
- **KPIs affichés par instrument (`NVDA`, `TSLA`, `^GSPC`)** :
  - Dernier cours de clôture (USD / points)
  - Performance totale sur la période (%) et **écart de performance relative vs S&P 500** (en points de pourcentage)
  - Volatilité annualisée (% — `std * sqrt(252)`)
  - Ratio de Sharpe annualisé
  - Drawdown maximal (%)
  - Value-at-Risk historique quotidienne à **95 %** et **99 %** (% de perte positive)
- **Graphiques interactifs Plotly** :
  1. **Performance Comparison (Base = 100)** : superposition des 3 courbes normalisées démarrant exactement à `100.0`, avec période, fréquence (`1d`) et unités explicites.
  2. **Écart de performance relative vs S&P 500 (pp)** : évolution de la sur-/sous-performance cumulée de `NVDA` et `TSLA` face au benchmark.
  3. **Drawdown historique (%)** : courbe sous l'eau (*underwater plot*) de chaque série sélectionnée.
  4. **Volatilité glissante annualisée (21 jours, %)** : suivi dynamique des régimes de volatilité.
  5. **Heatmap de corrélation des rendements journaliers** : matrice symétrique entre les instruments sélectionnés.
- **Interactions Dash minimales** :
  - Sélecteur multi-instruments (`NVDA`, `TSLA`, `^GSPC` benchmark clairement identifié).
  - Sélecteur de période (`3M`, `6M`, `YTD`, `1Y`).
  - Onglets de navigation (`Dashboard`, `Analytics`, `Data`, `About`) + bouton de rafraîchissement manuel.
  - Rafraîchissement automatique périodique (`dcc.Interval` toutes les 60 s) couplé au cache Parquet et bandeau d'état (source active, horodatage, version, messages d'alerte clairs sans crash en cas d'erreur).

## 6. Backlog et organisation GitHub
- **Issue #4** : `[M0] Compléter le cahier des charges initial (docs/PROJECT_SCOPE.md)` — *Owner : Maxence | Review : Paul & Camil*
- **Issue #5** *(Fermée)* : `[M2-Data] Univers 2+1 (NVDA, TSLA, S&P 500) et alignement 1 an sur dates communes` — *Owner : Camil / Paul | PRs #2, #3, #9, #10*
- **Issue #6** : `[M2-Analytics] Comparaison 3 séries : base 100, rendements et écarts vs S&P 500` — *Owner : Maxence | Review : Paul*
- **Issue #7** : `[M3-App] Dashboard Dash comparatif 3 séries, KPIs et gestion d'erreurs` — *Owner : Maxence / Camil | Review : Paul*
- **Issue #8** : `[M4-Release] Recette sur clone propre Linux (scripts/run.sh) et tag v1.0.0` — *Owner : Paul | PRs #11, #12 + recette finale & tag `v1.0.0`*

## 7. Procédure de lancement, tests, risques et exclusions
- **Lancement & tests** :
  - Linux / WSL (un seul script) : `./scripts/run.sh` (crée `.venv`, installe `requirements.txt`, exécute `pytest -q`, démarre Gunicorn sur `http://localhost:8050`).
  - Vérification complète : `./scripts/check.sh` (`ruff check`, `ruff format --check`, `pytest -q`, sonde `/health`).
  - Conteneurisation : `docker compose up -d --build` (avec `HEALTHCHECK` sur `/health`).
  - CI/CD GitHub Actions : `.github/workflows/ci.yml` (`lint` → `test`) sur chaque push/PR ; `.github/workflows/release.yml` déclenché sur tag `v*.*.*` conditionné à la réussite de la CI.
- **Risques & dépendances externes** :
  - Indisponibilité ou limitation de débit (rate-limit) de Yahoo Finance : mitigé par retry exponentiel (`tenacity`), cache disque Parquet TTL + dégradation gracieuse, et bandeau d'erreur explicite dans l'UI.
  - Absence de Terminal Bloomberg sur Linux/CI : mitigé par import paresseux de `blpapi` et tests unitaires entièrement mockés (zéro appel réseau en CI).
  - Fins de ligne Windows (CRLF) cassant les scripts bash : mitigé par `.gitattributes` (`*.sh text eol=lf`) et test automatisé dans `tests/test_deploy.py`.
- **Exclusions explicites** :
  - Aucun autre actif hors univers `2 + 1` par défaut (ex. `AAPL` exclu du périmètre initial).
  - Aucun secret, clé API ou fichier de données brut (`.env`, `.parquet`) versionné dans Git.
  - Les fixtures synthétiques utilisées dans `tests/` sont strictement réservées aux tests unitaires et ne sont jamais présentées comme des données de marché `LIVE`.
