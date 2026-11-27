# Plan — Observabilité (Grafana/Zipkin/Prometheus) + `comprehension1.md`

## Contexte / causes des « No data »
- **Dashboard ROI (roi.json)** : la datasource PostgreSQL pointe sur `smartdesk_dw`, mais `v_roi_daily` est dans **`ai_db`** → « No data » (Coût LLM, Appels, Valeur nette, Détail quotidien).
- **Dashboard Vue d'ensemble (smartdesk.json)** :
  - « Génération LLM » interroge `http_server_requests_seconds_count{uri=~"/api/ai/.*"}` (métrique Spring) → l'IA est **FastAPI** (métriques `llm_*`) → « No data ».
  - « Circuits ouverts » = `0` → **normal** (aucun circuit ouvert), pas un bug.
  - « Latence p95 » / « Requêtes » : OK dès qu'il y a du trafic récent.
- **Zipkin** : traçage activé par défaut (`TRACING_ENABLED=true`) ; « no data » tant qu'aucune requête n'a circulé → générer du trafic.

## Décisions
- Ajouter une **datasource PostgreSQL `ai_db`** et pointer le dashboard ROI dessus.
- Corriger le panneau « Génération LLM » pour utiliser les métriques **IA** (`llm_requests_total`, `llm_tokens_total`, `llm_cost_usd_total`).
- Documenter Prometheus/Zipkin/Grafana dans `COMMANDES.md` + créer `comprehension1.md` (explication simple + diagrammes ASCII).

## Tâches
### 1. Datasource Grafana `ai_db`
- Nouveau `docker/grafana/provisioning/datasources/postgres_ai.yml` : name `PostgreSQL-AI`, uid `postgres_ai`, url `postgres:5432`, database `ai_db`, user `support`, password `support_pass`.

### 2. `docker/grafana/provisioning/dashboards/roi.json`
- Remplacer `datasource.uid` `postgres` → `postgres_ai` (v_roi_daily est dans ai_db).

### 3. `docker/grafana/provisioning/dashboards/smartdesk.json`
- Panneau « Génération LLM » : 3 requêtes Prometheus IA →
  - appels : `sum(rate(llm_requests_total[5m]))`
  - tokens/s : `sum(rate(llm_tokens_total[5m]))`
  - coût : `sum(rate(llm_cost_usd_total[5m]))`
- Conserver les autres (Latence p95, Requêtes, JVM, Circuits=0 normal).

### 4. `COMMANDES.md`
- Section « Observabilité » enrichie : commandes de génération de trafic, requêtes Prometheus utiles (mots-clés), vérif cibles UP, Grafana (datasources/dashboards), Zipkin (traces).

### 5. `comprehension1.md` (nouveau, racine)
- Explication **simple** de toutes les notions/technologies/acteurs/scénarios, avec **diagrammes ASCII** :
  - Architecture globale (services + gateway + Kafka + Postgres + IA).
  - Acteurs (Collaborateur, Agent, Admin) et rôles.
  - Scénarios (login, ticket→Kafka→notification, chat RAG, ROI/FinOps, classifieur).
  - Notions : RAG, embeddings, FinOps, **valeur nette estimée** (temps économisé − coût), v_roi_daily, dbt (staging/marts), data warehouse, Flyway, MLOps (champion/abstention), observabilité.
  - Workflows (CI, données).

## Fichiers impactés
- `docker/grafana/provisioning/datasources/postgres_ai.yml` (nouveau)
- `docker/grafana/provisioning/dashboards/roi.json`
- `docker/grafana/provisioning/dashboards/smartdesk.json`
- `COMMANDES.md`
- `comprehension1.md` (nouveau)

## Risques
- Ne pas casser le build (JSON valide, YAML valide).
- Grafana provisionné au démarrage : recréer le conteneur pour recharger.

## Validation
1. JSON/YAML valides.
2. `docker compose --profile observability up -d` (recrée Grafana) + trafic.
3. Grafana : dashboard ROI (ai_db) affiche Coût/Appels/Valeur/Détail ; Vue d'ensemble : Génération LLM (llm_*) ; Zipkin : traces visibles.
4. `comprehension1.md` lisible.

## Hors scope
- Push/alerting, webhooks, retention fine.