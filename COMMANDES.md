# SmartDesk — Commandes & URLs de test

Plateforme microservices de support IT avec assistant RAG.
Ce fichier liste **toutes les URLs** et **toutes les commandes** pour démarrer,
tester et vérifier chaque fonctionnalité (WSL / Docker).

> Ports hôte (voir `.env`) : frontend `3000`, gateway `8088`, IA `8001`,
> auth `8081`, tickets `8082`, base de connaissances `8083`, notifications `8084`,
> PostgreSQL `5433`, Kafka `9092`, Ollama `11435`, Redis `6379`,
> Zipkin `9411`, Prometheus `9090`, Grafana `3001`, Metabase `3030` (optionnel).

---

## 1. Démarrage

```bash
cd /mnt/c/Users/user/Desktop/futur1

# Cœur (Postgres + 5 services + IA + frontend)
docker compose --profile core down
docker compose --profile core up -d --build

# Entrepôt de données (dbt) — sans Metabase (léger)
docker compose --profile data up -d dbt-runner

# Observabilité (Zipkin + Prometheus + Grafana)
docker compose --profile observability up -d

# État
docker compose ps
```

Attendre que l'IA soit **healthy** avant de tester le ROI :
```bash
until curl -sf http://localhost:8001/api/ai/health >/dev/null; do echo "… IA"; sleep 2; done
```

Arrêt propre :
```bash
docker compose --profile core --profile data --profile observability down
```

---

## 2. URLs à tester

| URL | À tester |
|---|---|
| http://localhost:3000 | Frontend (login `admin@smartdesk.io` / `Admin@12345`) |
| http://localhost:3000/#/roi | **Dashboard ROI & FinOps** (admin/agent) |
| http://localhost:8088 | Passerelle (redirige vers le frontend — normal) |
| http://localhost:8088/actuator/health | Santé passerelle |
| http://localhost:8001/docs | **Swagger** du service IA |
| http://localhost:8001/api/ai/health | Santé IA (fournisseur LLM, embeddings) |
| http://localhost:8081/swagger-ui.html | Swagger Auth |
| http://localhost:8082/swagger-ui.html | Swagger Tickets |
| http://localhost:8083/swagger-ui.html | Swagger Base de connaissances |
| http://localhost:8084/swagger-ui.html | Swagger Notifications |
| http://localhost:8088/swagger-ui.html | Swagger Gateway |
| http://localhost:9411 | Zipkin (traces) |
| http://localhost:9090 | Prometheus (cibles `smartdesk-*`) |
| http://localhost:3001 | Grafana (`admin` / `admin`) |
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

## 4. Scénarios de test

### 4.1 Santé & base
```bash
curl -s http://localhost:8001/api/ai/health | jq
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "\dt"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from v_roi_daily;"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from flyway_schema_history order by installed_rank;"
```

### 4.2 FinOps / ROI (temps réel)
```bash
# Coût + tokens par appel (l'IA journalise cost_usd)
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"message":"Comment me connecter au VPN ?"}' | jq '.answer'
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c \
  "select provider,model,prompt_tokens,output_tokens,cost_usd,status from llm_calls order by id desc limit 5;"

# Synthèse + série quotidienne (page ROI)
curl -s http://localhost:8088/api/ai/roi/summary -H "Authorization: Bearer $TOKEN" | jq
curl -s "http://localhost:8088/api/ai/roi/daily?days=30" -H "Authorization: Bearer $TOKEN" | jq
```

### 4.3 Classifieur ML (champion)
```bash
curl -s -X POST http://localhost:8088/api/ai/classify -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"subject":"VPN ne se connecte plus","description":"accès distant impossible"}' | jq
```

### 4.4 Tickets (dont enum invalide → 400)
```bash
# Lister
curl -s http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" | jq '.[0]'
# Créer
curl -s -X POST http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN HS","description":"accès distant impossible","category":"NETWORK","priority":"HIGH"}' | jq
# Enum invalide -> doit renvoyer 400 (et non 500)
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://localhost:8088/api/tickets \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"x","description":"y","category":"INVALIDE"}'
```

### 4.5 Base de connaissances (ingestion + recherche)
```bash
curl -s http://localhost:8088/api/kb/stats -H "Authorization: Bearer $TOKEN" | jq
curl -s "http://localhost:8088/api/kb/search?q=VPN&k=3" -H "Authorization: Bearer $TOKEN" | jq
```

### 4.6 Chat RAG (sources citées)
```bash
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment configurer Outlook sur un nouveau poste ?"}' | jq '{answer, sources}'
```

### 4.7 Entrepôt (marts) + qualité
```bash
docker compose logs dbt-runner
docker exec smartdesk-postgres-1 psql -U support -d smartdesk_dw -c "select * from marts.mart_roi_daily limit 5;"
```

### 4.8 Embeddings mxbai
```bash
curl -s http://localhost:8001/api/ai/health | jq '.embedding_provider'   # ollama:mxbai-embed-large
```

### 4.9 Évaluation RAG (retrieval)
```bash
python3 scripts/eval_rag.py --compare --min-recall 0.0
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_deepeval.py --no-judge
```

---

## 5. Observabilité
```bash
docker compose --profile observability up -d
# Zipkin : http://localhost:9411
# Prometheus : http://localhost:9090  (targets: smartdesk-*)
# Grafana : http://localhost:3001 (admin/admin)
```

## 6. Base de données
```bash
docker exec -it smartdesk-postgres-1 psql -U support -d postgres -c "\l"
# Bases : auth_db, ticket_db, kb_db, notification_db, ai_db, smartdesk_dw
```

## 7. Dépannage
```bash
docker compose logs -f ai-assistant-service        # migrations, embeddings, LLM
docker compose logs -f api-gateway                 # routes, CORS
docker compose ps                                  # healthy / starting
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from flyway_schema_history;"
```