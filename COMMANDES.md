# SmartDesk — Commandes & URLs de test

Plateforme microservices de support IT avec assistant RAG, FinOps/ROI et MLOps.
Ce fichier liste **toutes les URLs** et **tous les scénarios** pour démarrer,
tester et vérifier chaque fonctionnalité (WSL / Docker).

> Ports hôte (voir `.env`) : frontend `3000`, gateway `8088`, IA `8001`,
> auth `8081`, tickets `8082`, base de connaissances `8083`, notifications `8084`,
> PostgreSQL `5433`, Kafka `9092`, Ollama `11435`, Redis `6379`,
> Zipkin `9411`, Prometheus `9091`, Grafana `3001`, Metabase `3030` (optionnel).

---

## 1. Démarrage (build rapide)

```bash
cd /mnt/c/Users/user/Desktop/futur1

# Arrêt propre
docker compose --profile core --profile data --profile observability down

# Cœur (Postgres + 5 services + IA + frontend) — build séquentiel (4 Go)
COMPOSE_PARALLEL_LIMIT=1 docker compose --profile core up -d --build

# Entrepôt (dbt) — léger, sans Metabase
COMPOSE_PARALLEL_LIMIT=1 docker compose --profile data up -d --build dbt-runner

# Observabilité (à la demande seulement)
COMPOSE_PARALLEL_LIMIT=1 docker compose --profile observability up -d

# État
docker compose ps
```

Attendre que l'IA soit **healthy** avant de tester le ROI/classifieur :
```bash
until curl -sf http://localhost:8001/api/ai/health >/dev/null; do echo "… IA"; sleep 2; done
```

> Build le plus rapide (sans Maven dans Docker) : `mvn -B -DskipTests -Dmaven.test.skip=true package`
> puis `COMPOSE_PARALLEL_LIMIT=1 docker compose -f docker-compose.prebuilt.yml --profile core up -d`.

Arrêt propre :
```bash
docker compose --profile core --profile data --profile observability down
```

---

## 2. Toutes les URLs

| URL | Rôle |
|---|---|
| http://localhost:3000 | Frontend (login `admin@smartdesk.io` / `Admin@12345`) |
| http://localhost:3000/#/roi | **Dashboard ROI & FinOps** (admin/agent) |
| http://localhost:3000/#/dashboard | Vue d'ensemble |
| http://localhost:3000/#/chat | Assistant IA (RAG) |
| http://localhost:3000/#/tickets | Tickets |
| http://localhost:3000/#/kb | Base de connaissances |
| http://localhost:3000/#/users | Utilisateurs (admin) |
| http://localhost:8088 | Passerelle (redirige vers le frontend — normal) |
| http://localhost:8088/actuator/health | Santé passerelle |
| http://localhost:8088/api | Infos routes (JSON) |
| http://localhost:8001/docs | **Swagger IA** (FastAPI) |
| http://localhost:8001/api/ai/health | Santé IA (LLM, embeddings, nb docs) |
| http://localhost:8001/api/ai/ready | Readiness (DB + modèle) |
| http://localhost:8081/swagger-ui.html | Swagger Auth |
| http://localhost:8082/swagger-ui.html | Swagger Tickets |
| http://localhost:8083/swagger-ui.html | Swagger Base de connaissances |
| http://localhost:8084/swagger-ui.html | Swagger Notifications |
| http://localhost:8088/swagger-ui.html | Swagger Gateway |
| http://localhost:9411 | Zipkin (traces) — profil observability |
| http://localhost:9411/zipkin/ | Zipkin UI |
| http://localhost:9091 | Prometheus (cibles `smartdesk-*`) — profil observability |
| http://localhost:3001 | Grafana (`admin`/`admin`) — profil observability |
| http://localhost:3030 | Metabase (optionnel, non installé par défaut) |

---

## 3. Connexion & token

```bash
TOKEN=$(curl -s -X POST http://localhost:8088/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agent@smartdesk.io","password":"Agent@12345"}' | jq -r .token)
echo "$TOKEN"
```

---

## 4. Scénarios de test (tous les fonctionnels)

### 4.1 Santé & readiness
```bash
curl -s http://localhost:8001/api/ai/health | jq
curl -s http://localhost:8001/api/ai/ready | jq
curl -s http://localhost:8088/actuator/health | jq
docker compose ps
```

### 4.2 Base de données (6 bases)
```bash
docker exec -it smartdesk-postgres-1 psql -U support -d postgres -c "\l"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "\dt"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select version,success from flyway_schema_history order by installed_rank;"
```

### 4.3 FinOps / ROI (temps réel)
```bash
# Un appel LLM journalise cost_usd + tokens
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"message":"Comment me connecter au VPN ?"}' | jq '.answer'
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c \
  "select provider,model,prompt_tokens,output_tokens,cost_usd,status from llm_calls order by id desc limit 5;"

# Synthèse + série quotidienne (page ROI)
curl -s http://localhost:8088/api/ai/roi/summary -H "Authorization: Bearer $TOKEN" | jq
curl -s "http://localhost:8088/api/ai/roi/daily?days=30" -H "Authorization: Bearer $TOKEN" | jq
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from v_roi_daily;"
```

### 4.4 Classifieur ML (champion, calibré + abstention)
```bash
curl -s -X POST http://localhost:8088/api/ai/classify -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"subject":"VPN ne se connecte plus","description":"accès distant impossible"}' | jq
# Réponse ambiguë -> category "OTHER" (abstention, validation humaine)
curl -s -X POST http://localhost:8088/api/ai/classify -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"subject":"ça marche pas","description":"??"}' | jq
```

### 4.5 Tickets (CRUD + enum invalide -> 400)
```bash
curl -s http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" | jq '.[0]'
curl -s -X POST http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN HS","description":"accès distant impossible","category":"NETWORK","priority":"HIGH"}' | jq
# Enum invalide -> 400 (et non 500)
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://localhost:8088/api/tickets \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"x","description":"y","category":"INVALIDE"}'
```

### 4.6 Base de connaissances (liste + stats)
```bash
curl -s http://localhost:8088/api/kb/stats -H "Authorization: Bearer $TOKEN" | jq
curl -s http://localhost:8088/api/kb/documents -H "Authorization: Bearer $TOKEN" | jq
# Recherche documentaire -> via l'assistant IA (RAG) : /api/ai/chat (voir 4.7)
```

### 4.7 Chat RAG (sources citées) + streaming
```bash
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment configurer Outlook sur un nouveau poste ?"}' | jq '{answer, sources}'
```

### 4.8 Conversations & feedback
```bash
curl -s "http://localhost:8088/api/ai/conversations?user_id=$USER_ID" -H "Authorization: Bearer $TOKEN" | jq
curl -s -X POST http://localhost:8088/api/ai/feedback -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"request_id":"...","rating":1}' | jq
```

### 4.9 Notifications
```bash
curl -s "http://localhost:8088/api/notifications?limit=20" -H "Authorization: Bearer $TOKEN" | jq
curl -s http://localhost:8088/api/notifications/unread-count -H "Authorization: Bearer $TOKEN" | jq
```

### 4.10 Utilisateurs (admin)
```bash
curl -s http://localhost:8088/api/auth/users -H "Authorization: Bearer $TOKEN" | jq
curl -s http://localhost:8088/api/auth/stats -H "Authorization: Bearer $TOKEN" | jq
```

### 4.11 Embeddings mxbai
```bash
curl -s http://localhost:8001/api/ai/health | jq '.embedding_provider'   # ollama:mxbai-embed-large
```

### 4.12 Entrepôt (marts) + qualité
```bash
docker compose logs dbt-runner
docker exec smartdesk-postgres-1 psql -U support -d smartdesk_dw -c "select * from marts.mart_roi_daily limit 5;"
```

### 4.13 Évaluation RAG & ML
```bash
# Dépendances hôte (une fois) : pip install httpx scikit-learn pandas joblib
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_rag.py --compare --min-recall 0.3
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_deepeval.py --no-judge   # (pip install deepeval)
python3 data-platform/ml/train.py
python3 scripts/eval_ml.py --fail-under-real 0.65
cat docs/models/classification_report.md
```

---

## 5. Kafka (bus d'événements)

```bash
# Liste des topics
docker exec smartdesk-kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
# Créer un ticket (déclenche un événement) puis vérifier les notifications
curl -s -X POST http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Test Kafka","description":"vérif event","category":"OTHER","priority":"LOW"}' >/dev/null
# Consommer le topic (Ctrl+C pour arrêter)
docker exec smartdesk-kafka-1 /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 --topic ticket-events --from-beginning --max-messages 5
```

## 6. Redis (cache) — profil `cache`
```bash
# Redis n'est PAS démarré en profil core ; l'activer à la demande :
COMPOSE_PARALLEL_LIMIT=1 docker compose --profile cache up -d redis
docker exec smartdesk-redis-1 redis-cli ping            # PONG
docker exec smartdesk-redis-1 redis-cli keys '*'
docker exec smartdesk-redis-1 redis-cli dbsize
# Pour que le service KB utilise Redis : CACHE_TYPE=redis (sinon cache mémoire).
```

## 7. Observabilité (à la demande)
```bash
COMPOSE_PARALLEL_LIMIT=1 docker compose --profile observability up -d
# Zipkin : http://localhost:9411/zipkin/   (traces)
# Prometheus : http://localhost:9091  (Status -> Targets doit etre UP)
# Grafana : http://localhost:3001 (admin/admin) -> dossiers "SmartDesk"
```

### 7.1 Générer du trafic (sinon « No data »)
```bash
TOKEN=$(curl -s -X POST http://localhost:8088/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@smartdesk.io","password":"Admin@12345"}' | jq -r .token)
for i in $(seq 1 10); do
  curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' -d '{"message":"Comment me connecter au VPN ?"}' >/dev/null
  curl -s http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" >/dev/null
done
```

### 7.2 Requêtes Prometheus utiles (mots-clés)
```promql
# Trafic HTTP par service
sum by (application) (rate(http_server_requests_seconds_count[1m]))
# Latence p95
1000 * histogram_quantile(0.95, sum by (le,application) (rate(http_server_requests_seconds_bucket[5m])))
# Métriques IA (FastAPI)
sum(rate(llm_requests_total[5m]))        # appels LLM/s
sum(rate(llm_tokens_total[5m]))          # tokens/s
sum(rate(llm_cost_usd_total[5m]))        # coût USD/s
llm_breaker                             # disjoncteur (1=open)
# Mémoire JVM
sum by (application) (jvm_memory_used_bytes{area="heap"})/1024/1024
```

### 7.3 Grafana (dashboards provisionnés)
- **SmartDesk — vue d'ensemble** (Prometheus) : requêtes, latence p95, JVM, circuits, génération LLM.
- **SmartDesk — ROI & FinOps** (PostgreSQL `ai_db`) : coût, appels, valeur nette, détail `v_roi_daily`.
- Datasources : `Prometheus`, `PostgreSQL` (smartdesk_dw), `PostgreSQL-AI` (ai_db).

### 7.4 Zipkin
- Activer le traçage (par défaut) puis générer du trafic (7.1) → traces visibles sur http://localhost:9411/zipkin/.

## 8. Dépannage
```bash
docker compose logs -f ai-assistant-service        # migrations, embeddings, LLM
docker compose logs -f api-gateway                 # routes, CORS
docker compose logs -f ticket-service              # enum 400, Kafka
docker compose ps                                  # healthy / starting
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from flyway_schema_history;"
docker exec smartdesk-redis-1 redis-cli ping
docker exec smartdesk-kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
```

---

## 9. Tests automatisés du projet (à exécuter)

> Prérequis : stack démarrée (`docker compose --profile core up -d`).
> Les scripts Python demandent : `pip install httpx scikit-learn pandas joblib` (et `deepeval` pour DeepEval).

### 9.1 Vérification d'état (rapide)
```bash
bash scripts/check_stack.sh            # codes HTTP de tous les services
bash scripts/smoke_test.sh             # parcours login -> tickets -> KB -> IA
```

### 9.2 Bout-en-bout (E2E)
```bash
# Scénario complet (CRUD, RAG, agent, notifications) via gateway 8088
python3 scripts/full_check.py
# Scénario E2E historique
python3 scripts/e2e_test.py
# Vérification UI (Chrome requis, captures dans .run/ui/)
python3 scripts/ui_check.py
```

### 9.3 Charge
```bash
python3 scripts/load_test.py           # 10 workers x 30 s sur http://localhost:8088
```

### 9.4 Qualité RAG & ML
```bash
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_rag.py --compare --min-recall 0.3
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_deepeval.py --no-judge
python3 data-platform/ml/train.py
python3 scripts/eval_ml.py --fail-under-real 0.65
```

### 9.5 Tests unitaires / intégration (Java)
```bash
mvn -B test                                   # tous les tests (dont Testcontainers)
mvn -B -pl services/ticket-service -am test   # ticket-service (enum 400, 201)
```

### 9.6 CI (déclenchée au push)
- Backend (mvn verify), IA (compile + pip-audit), **ml-eval** (F1 réel bloquant),
  frontend (build), Trivy, manifestes (kubeconform), **rag-eval** (bloquant), DeepEval.

---

## 10. Concepts d'infra — où les voir / visualiser
Ces notions n'ont pas d'UI dédiée (elles sont transverses) ; on les observe via logs/observabilité :

| Concept | Où le voir |
|---|---|
| **dbt** (staging/marts) | `docker compose logs dbt-runner` ; `select * from smartdesk_dw.marts.mart_roi_daily;` |
| **Kafka** (events) | `kafka-topics.sh --list` ; `kafka-console-consumer.sh --topic ticket-events` ; notifications UI |
| **Embeddings** (mxbai) | `curl -s localhost:8001/api/ai/health \| jq .embedding_provider` |
| **Flyway** (migrations ai_db) | `select * from ai_db.flyway_schema_history;` |
| **FinOps / temps réel** | page **ROI & FinOps** (`#/roi`) + `v_roi_daily` + Prometheus `llm_cost_usd_total` |
| **MLOps** (champion) | page ROI (F1 réel/synthétique, SHA, seuil) + `docs/models/` |
| **Traces / métriques** | Zipkin `:9411`, Prometheus `:9091`, Grafana `:3001` |