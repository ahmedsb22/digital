# ADR 0004 — Entrepôt PostgreSQL + dbt plutôt que ClickHouse/Snowflake
## Contexte
4 Go de RAM ; PostgreSQL 16 déjà en place ; besoin de marts ROI auditables.
## Décision
Base `smartdesk_dw` dans la même instance, schémas `staging`/`marts`, dbt-postgres.
Vue `v_roi_daily` côté `ai_db` pour la lecture temps réel, `mart_roi_daily` côté DW
pour l'historique. Toute donnée générée porte `is_synthetic=true` et est exclue du ROI.
## Alternatives écartées
ClickHouse (~2 Go常驻), Snowflake/BigQuery (coût, hors ligne impossible), DuckDB
(excellent en local mais pas de service multi-utilisateurs pour Metabase).
## Conséquences
+ RAM maîtrisée, SQL unique, tests dbt natifs.
− Pas de séparation physique des charges analytiques/transactionnelles.
## Formules (défendables en soutenance)
- `deflected_est = max(feedback_positifs - tickets_résolus, 0)` → **approximation**
- `hours_saved = deflected_est × handle_minutes_mesuré / 60`
- `net_value = hours_saved × taux_horaire − coût_LLM`
- Limites : déflexion non causale, échantillon faible, pas de groupe témoin.
