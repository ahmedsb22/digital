# SmartDesk â€” Commandes & URLs de test

Plateforme microservices de support IT avec assistant RAG.
Ce fichier liste **toutes les URLs** et **toutes les commandes** pour dÃ©marrer,
tester et vÃ©rifier chaque fonctionnalitÃ© (WSL / Docker).

> Ports hÃ´te (voir `.env`) : frontend `3000`, gateway `8088`, IA `8001`,
> auth `8081`, tickets `8082`, base de connaissances `8083`, notifications `8084`,
> PostgreSQL `5433`, Kafka `9092`, Ollama `11435`, Redis `6379`,
> Zipkin `9411`, Prometheus `9091`, Grafana `3001`, Metabase `3030` (optionnel).

---

## 1. DÃ©marrage

```bash
cd /mnt/c/Users/user/Desktop/futur1

# CÅ“ur (Postgres + 5 services + IA + frontend)
docker compose --profile core down
docker compose --profile core up -d --build

# EntrepÃ´t de donnÃ©es (dbt) â€” sans Metabase (lÃ©ger)
docker compose --profile data up -d dbt-runner

# ObservabilitÃ© (Zipkin + Prometheus + Grafana)
docker compose --profile observability up -d

# Ã‰tat
docker compose ps
```

Attendre que l'IA soit **healthy** avant de tester le ROI :
```bash
until curl -sf http://localhost:8001/api/ai/health >/dev/null; do echo "â€¦ IA"; sleep 2; done
```

ArrÃªt propre :
```bash
docker compose --profile core --profile data --profile observability down
```

---

## 2. URLs Ã  tester

| URL | Ã€ tester |
|---|---|
| http://localhost:3000 | Frontend (login `admin@smartdesk.io` / `Admin@12345`) |
| http://localhost:3000/#/roi | **Dashboard ROI & FinOps** (admin/agent) |
| http://localhost:8088 | Passerelle (redirige vers le frontend â€” normal) |
| http://localhost:8088/actuator/health | SantÃ© passerelle |
| http://localhost:8001/docs | **Swagger** du service IA |
| http://localhost:8001/api/ai/health | SantÃ© IA (fournisseur LLM, embeddings) |
| http://localhost:8081/swagger-ui.html | Swagger Auth |
| http://localhost:8082/swagger-ui.html | Swagger Tickets |
| http://localhost:8083/swagger-ui.html | Swagger Base de connaissances |
| http://localhost:8084/swagger-ui.html | Swagger Notifications |
| http://localhost:8088/swagger-ui.html | Swagger Gateway |
| http://localhost:9411 | Zipkin (traces) |
| http://localhost:9091 | Prometheus (cibles `smartdesk-*`) |
| http://localhost:3001 | Grafana (`admin` / `admin`) |
| http://localhost:3030 | Metabase (optionnel, non installÃ© par dÃ©faut) |

---

## 3. Connexion & token

```bash
TOKEN=$(curl -s -X POST http://localhost:8088/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agent@smartdesk.io","password":"Agent@12345"}' | jq -r .token)
echo "$TOKEN"
```

---

## 4. ScÃ©narios de test

### 4.1 SantÃ© & base
```bash
curl -s http://localhost:8001/api/ai/health | jq
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "\dt"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from v_roi_daily;"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from flyway_schema_history order by installed_rank;"
```

### 4.2 FinOps / ROI (temps rÃ©el)
```bash
# CoÃ»t + tokens par appel (l'IA journalise cost_usd)
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"message":"Comment me connecter au VPN ?"}' | jq '.answer'
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c \
  "select provider,model,prompt_tokens,output_tokens,cost_usd,status from llm_calls order by id desc limit 5;"

# SynthÃ¨se + sÃ©rie quotidienne (page ROI)
curl -s http://localhost:8088/api/ai/roi/summary -H "Authorization: Bearer $TOKEN" | jq
curl -s "http://localhost:8088/api/ai/roi/daily?days=30" -H "Authorization: Bearer $TOKEN" | jq
```

### 4.3 Classifieur ML (champion)
```bash
curl -s -X POST http://localhost:8088/api/ai/classify -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"subject":"VPN ne se connecte plus","description":"accÃ¨s distant impossible"}' | jq
```

### 4.4 Tickets (dont enum invalide â†’ 400)
```bash
# Lister
curl -s http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" | jq '.[0]'
# CrÃ©er
curl -s -X POST http://localhost:8088/api/tickets -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN HS","description":"accÃ¨s distant impossible","category":"NETWORK","priority":"HIGH"}' | jq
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

### 4.6 Chat RAG (sources citÃ©es)
```bash
curl -s -X POST http://localhost:8088/api/ai/chat -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment configurer Outlook sur un nouveau poste ?"}' | jq '{answer, sources}'
```

### 4.7 EntrepÃ´t (marts) + qualitÃ©
```bash
docker compose logs dbt-runner
docker exec smartdesk-postgres-1 psql -U support -d smartdesk_dw -c "select * from marts.mart_roi_daily limit 5;"
```

### 4.8 Embeddings mxbai
```bash
curl -s http://localhost:8001/api/ai/health | jq '.embedding_provider'   # ollama:mxbai-embed-large
```

### 4.9 Ã‰valuation RAG (retrieval)
```bash
python3 scripts/eval_rag.py --compare --min-recall 0.0
AI_URL=http://127.0.0.1:8001 python3 scripts/eval_deepeval.py --no-judge
```

---

## 5. ObservabilitÃ©
```bash
docker compose --profile observability up -d
# Zipkin : http://localhost:9411
# Prometheus : http://localhost:9091  (targets: smartdesk-*)
# Grafana : http://localhost:3001 (admin/admin)
```

## 6. Base de donnÃ©es
```bash
docker exec -it smartdesk-postgres-1 psql -U support -d postgres -c "\l"
# Bases : auth_db, ticket_db, kb_db, notification_db, ai_db, smartdesk_dw
```

## 7. DÃ©pannage
```bash
docker compose logs -f ai-assistant-service        # migrations, embeddings, LLM
docker compose logs -f api-gateway                 # routes, CORS
docker compose ps                                  # healthy / starting
docker exec smartdesk-postgres-1 psql -U support -d ai_db -c "select * from flyway_schema_history;"
```
