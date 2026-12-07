# Project Scope — MarketPulse (ESILV A4 IF)

> Squelette du cahier des charges initial (Section 7.1 du cadrage V2.0) — **à compléter par l'équipe** (voir Issue #4).

## 1. Équipe, référent, dépôt et statut de validation
- **Équipe** : Paul, Camil, Maxence
- **Référent** : Maxence
- **Dépôt GitHub** : `https://github.com/makssito/esilv-marketpulse-if1-t02`
- **Rôles** : <!-- À compléter -->
- **Dates & statut de validation** : <!-- À compléter -->

## 2. Question financière et public visé
<!-- Pourquoi comparer NVDA et TSLA au S&P 500 ? Quel est le public visé ? -->

## 3. Univers financier (2 + 1)
- **Indice de référence (benchmark)** : S&P 500 (`^GSPC` / `SPX Index`)
- **Instrument A** : NVIDIA (`NVDA` / `NVDA US Equity`)
- **Instrument B** : Tesla (`TSLA` / `TSLA US Equity`)
- **Place de cotation, source, disponibilité et justification du choix** : <!-- À compléter -->

## 4. Période, fréquence et hypothèses de données
- **Période cible** : 1 an (`DEFAULT_LOOKBACK_DAYS = 365`)
- **Fréquence** : journalière (`1d`)
- **Champs de prix retenus et hypothèses d'ajustement** : <!-- À compléter -->
- **Gestion des jours non cotés et dates manquantes** : <!-- À compléter -->

## 5. KPI, graphiques et interactions Dash
<!-- Liste des KPI, graphiques prévus (base 100, rendements, écarts vs S&P 500...), croquis/description de la page Dash et interactions minimum. -->

## 6. Backlog et organisation GitHub
- Issue #4 : `[M0] Compléter le cahier des charges initial (docs/PROJECT_SCOPE.md)`
- Issue #5 : `[M2-Data] Univers 2+1 (NVDA, TSLA, S&P 500) et alignement 1 an sur dates communes`
- Issue #6 : `[M2-Analytics] Comparaison 3 séries : base 100, rendements et écarts vs S&P 500`
- Issue #7 : `[M3-App] Dashboard Dash comparatif 3 séries, KPIs et gestion d'erreurs`
- Issue #8 : `[M4-Release] Recette sur clone propre Linux (scripts/run.sh) et tag v1.0.0`
<!-- Compléter les critères d'acceptation détaillés, développeurs et reviewers si besoin. -->

## 7. Procédure de lancement, tests, risques et exclusions
- **Lancement & tests** : <!-- À compléter -->
- **Risques & dépendances externes** : <!-- À compléter -->
- **Exclusions explicites** : <!-- Ex. AAPL exclu, fixtures hors ligne jamais présentées comme LIVE -->
