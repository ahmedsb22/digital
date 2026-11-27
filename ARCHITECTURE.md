# SmartDesk â€” Architecture & technologies

Plateforme **microservices** de support informatique avec **assistant RAG**,
**gouvernance FinOps** (coÃ»t des LLM), **entrepÃ´t de donnÃ©es** (dbt) et
**MLOps** (modÃ¨le champion de catÃ©gorisation).

---

## 1. Vue d'ensemble

```
                    â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
   Navigateur  â”€â”€â”€â–¶ â”‚  Frontend React (Vite)    â”‚  :3000 (nginx en Docker)
                    â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                 â”‚ /api/*
                    â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                    â”‚  API Gateway (Spring      â”‚  :8088  (WebFlux, JWT, CORS)
                    â”‚  Cloud Gateway, reactive) â”‚
                    â””â”€â”€â”€â”¬â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”¬â”€â”€â”€â”˜
          /api/auth   â”‚    â”‚    â”‚    â”‚    â”‚
        â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â” â”Œâ”€â–¼â”€â”€â”€â”€â–¼â”€â” â”Œâ–¼â”€â”€â”€â”€â”€â”€â”€â”€â” â”Œâ–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
        â”‚ auth-service â”‚ â”‚ ticket â”‚ â”‚ kb-svc  â”‚ â”‚ notif-svc  â”‚  :8081-8084
        â”‚ (Spring MVC) â”‚ â”‚ -svc   â”‚ â”‚ (MVC)   â”‚ â”‚ (MVC)      â”‚
        â””â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”¬â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”˜
               â”‚             â”‚           â”‚            â”‚
               â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                 â”‚
                    â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                    â”‚  PostgreSQL 16 + pgvector â”‚  :5433
                    â”‚  6 bases (auth/ticket/kb/  â”‚
                    â”‚  notif/ai + smartdesk_dw) â”‚
                    â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                 â”‚
                    â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                    â”‚  Service IA (FastAPI)     â”‚  :8001
                    â”‚  RAG, passerelle LLM,     â”‚
                    â”‚  embeddings, classifieur  â”‚
                    â””â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                           â”‚           â”‚
                    â”Œâ”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â” â”Œâ”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                    â”‚ Ollama     â”‚ â”‚ LLM externes   â”‚ Groq / DeepInfra
                    â”‚ (mxbai)    â”‚ â”‚ (fallback)     â”‚
                    â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜

   Kafka :9092 (Ã©vÃ©nements)   Redis :6379 (cache)
   Zipkin :9411 Â· Prometheus :9091 Â· Grafana :3001 (observabilitÃ©)
   dbt-runner (profil data) â†’ matÃ©rialise smartdesk_dw (staging/marts)
```

---

## 2. Composants

### 2.1 Frontend â€” React + Vite (`frontend/`)
- **React 18**, build **Vite**, styles CSS sur mesure (thÃ¨me clair, responsive).
- Pages : `DashboardPage`, `ChatPage`, `TicketsPage`, `KnowledgePage`, `UsersPage`,
  `RoiPage` (ROI & FinOps), `LoginPage`, `ResetPasswordPage`.
- `api.js` : wrapper `fetch` (token JWT, gestion 401, SSE pour le streaming).
- En Docker : build statique servi par **nginx** (`docker/frontend.Dockerfile`).

### 2.2 API Gateway â€” Spring Cloud Gateway (`services/api-gateway`)
- **Spring Boot 3.2.5**, **Spring Cloud Gateway (WebFlux, rÃ©actif)**.
- Routes `/api/auth|tickets|kb|notifications|ai/**` vers les services.
- **JWT** (commun `common`), **CORS** (origine frontend), `DedupeResponseHeader`.
- Swagger UI : `/swagger-ui.html` (springdoc webflux).

### 2.3 Services mÃ©tier â€” Spring Boot MVC (`services/*`)
- **auth-service** : comptes, rÃ´les (COLLABORATOR/AGENT/ADMIN), JWT, reset SMTP.
- **ticket-service** : tickets, commentaires, piÃ¨ces jointes, audit, **validation
  d'enum â†’ 400** (HttpMessageNotReadableException), suggestion IA.
- **knowledge-base-service** : documents, ingestion, chunking, indexation pgvector.
- **notification-service** : notifications (Kafka + HTTP), non-lus.
- **common** : JWT, rÃ´les, Ã©vÃ©nements, en-tÃªtes de sÃ©curitÃ© (lib partagÃ©e).
- **Flyway** pour les migrations SQL de chaque base.

### 2.4 Service IA â€” FastAPI (`ai-service/`)
- **FastAPI** (Python 3.11), `uvicorn`, `psycopg` (pgvector).
- **RAG** : ingestion (PDF/DOCX/TXT), chunking, embeddings, recherche hybride,
  re-ranking, gÃ©nÃ©ration sourcÃ©e (`[S1]`, `[S2]`â€¦).
- **Passerelle LLM** (`llm_gateway.py`) : registre YAML (Groq, DeepInfra, Ollama),
  disjoncteur (circuit breaker), bascule, JSON/tools/streaming.
- **Embeddings** : `mxbai-embed-large` via Ollama (rÃ©solution auto de l'IP hÃ´te),
  repli dÃ©terministe `hash:1024`.
- **Classifieur ML** : `POST /api/ai/classify` (modÃ¨le champion scikit-learn).
- **FinOps** : `pricing.py` calcule `cost_usd` par appel (tokens Ã— prix).
- **Migrations** : versionnÃ©es faÃ§on Flyway (`V1/V2/V3`) + `v_roi_daily`.
- **ObservabilitÃ©** : Prometheus (`metrics.py`), health, JSON (pas de prompt stockÃ©).

### 2.5 DonnÃ©es â€” PostgreSQL 16 + pgvector (`postgres`)
- Image `pgvector/pgvector:pg16`.
- **6 bases** : `auth_db`, `ticket_db`, `kb_db`, `notification_db`, `ai_db`,
  `smartdesk_dw` (entrepÃ´t).
- `postgres-init` : crÃ©e les bases + extensions `vector` (ai_db) et `dblink` (DW).

### 2.6 EntrepÃ´t â€” dbt (`data-platform/`)
- **dbt-postgres**, profils paramÃ©trÃ©s (env/vars), schÃ©mas `staging` (vues) et
  `marts` (tables).
- `stg_llm_calls`, `stg_tickets` (via `dblink`), `mart_roi_daily` (ROI/tickets).
- Test de qualitÃ© `assert_positive_roi`.
- **dbt-runner** (profil `data`) : ordonnanceur lÃ©ger (boucle horaire) qui
  matÃ©rialise l'entrepÃ´t. **Metabase** optionnel (profil `data`).

### 2.7 MLOps (`data-platform/ml/`)
- `train.py` : TF-IDF + **LogisticRegression** vs LLM zero-shot, **MLflow**
  (file:./mlruns), registre `champion`/`challenger`.
- Promotion si **F1 â‰¥ champion + 0,02** ; artefact `models/champion.joblib` +
  `champion.json` (**dataset_sha**).
- `drift.py` : dÃ©rive (Evidently ou **PSI** numpy).

### 2.8 Bus d'Ã©vÃ©nements â€” Kafka (`kafka`)
- **Kafka 3.9.1** (KRaft), `kafka-init` (topics).
- Ã‰vÃ©nements ticket â†’ notifications, audit.

### 2.9 Cache â€” Redis (`redis`)
- Cache simple/Redis (`CACHE_TYPE`), health Redis dÃ©sactivable.

### 2.10 ObservabilitÃ©
- **Zipkin** (traces distribuÃ©es, `micrometer-tracing-bridge-brave`).
- **Prometheus** (mÃ©triques `/actuator/prometheus`, `llm_cost_usd_total`, etc.).
- **Grafana** (dashboards, datasource Prometheus provisionnÃ©e).

---

## 3. Flux fonctionnels

- **Login** : frontend â†’ gateway â†’ auth-service (JWT) â†’ stockage token.
- **Ticket** : frontend â†’ gateway â†’ ticket-service (validation, audit) â†’ Kafka â†’
  notification-service.
- **Chat RAG** : frontend (SSE) â†’ gateway â†’ IA : recherche pgvector â†’ (rewrite/
  rerank LLM) â†’ gÃ©nÃ©ration sourcÃ©e â†’ journalisation `llm_calls` (tokens + `cost_usd`).
- **ROI** : frontend â†’ IA `/api/ai/roi/*` â†’ vue `v_roi_daily` (temps rÃ©el) ;
  historique complet via `mart_roi_daily` (dbt).
- **Classifieur** : ticket-service/frontend â†’ IA `/api/ai/classify` â†’ champion ML.

---

## 4. Gouvernance FinOps & ROI (ADR 0004/0005)
- Chaque appel LLM est journalisÃ© (`llm_calls`) avec **tokens** et **`cost_usd`**
  (estimÃ© par `pricing.py`, surchargeable via `LLM_PRICING_FILE`).
- **`v_roi_daily`** (ai_db) : agrÃ©gat temps rÃ©el (coÃ»ts, tokens, feedback, valeur
  nette estimÃ©e) â€” crÃ©Ã© Ã  chaque dÃ©marrage (`_ensure_objects`).
- **`mart_roi_daily`** (smartdesk_dw) : historique avec tickets (dbt).
- MÃ©triques Prometheus `llm_cost_usd_total`, `llm_tokens_total`, `llm_requests_total`.

---

## 5. CI/CD (`.github/workflows/`)
- **ci.yml** : backend (mvn verify), IA (compile + pip-audit), frontend (build),
  Trivy (non bloquant), manifestes (kubeconform), **rag-eval** (retrieval).
- **images.yml** : build & push des images vers **GHCR** (java, frontend, ai).
- **eval.yml** : **DeepEval** (score RAG, seuil bloquant).
- **DÃ©ploiement** : `deploy/` (Terraform, Kubernetes, ArgoCD).

---

## 6. Technologies (synthÃ¨se)

| Couche | Technologies |
|---|---|
| Frontend | React 18, Vite, CSS, nginx |
| Gateway | Spring Boot 3.2.5, Spring Cloud Gateway (WebFlux), JWT |
| Services | Spring Boot 3.2.5 (MVC), Spring Data JPA, Flyway, Validation |
| IA | Python 3.11, FastAPI, uvicorn, psycopg, pgvector, httpx |
| LLM | Groq, DeepInfra, Ollama (qwen2.5-coder, mxbai-embed-large) |
| ML | scikit-learn, MLflow, pandas, joblib, Evidently/PSI |
| DonnÃ©es | PostgreSQL 16 + pgvector, dbt-postgres, dblink |
| Event/Cache | Kafka 3.9.1 (KRaft), Redis |
| ObservabilitÃ© | Zipkin, Prometheus, Grafana |
| CI/CD | GitHub Actions, GHCR, Trivy, SonarCloud, kubeconform, Terraform, ArgoCD |
| Build | Maven (Java 21), Docker Compose (profils) |

---

## 7. Profils Docker Compose
- **core** : Postgres + 5 services + IA + frontend.
- **data** : dbt-runner (+ Metabase optionnel) â€” Postgres inclus.
- **observability** : Zipkin + Prometheus + Grafana.
- **ollama** : Ollama en conteneur (sinon hÃ´te).
- **kafka / monitoring / ml** : services complÃ©mentaires.

## 8. Ports (hÃ´te)
`3000` frontend Â· `8088` gateway Â· `8081-8084` services Â· `8001` IA Â·
`5433` Postgres Â· `9092` Kafka Â· `11435` Ollama Â· `6379` Redis Â·
`9411` Zipkin Â· `9091` Prometheus Â· `3001` Grafana Â· `3030` Metabase (option).

## 9. ML & qualité (soutenance)
- Classifieur calibré + abstention ; évaluation synthétique vs réelle (F1 réel bloquant en CI, `ml-eval`).
- Rapports : `docs/models/classification_report.md`, `model_card.md` ; démo : `DEMO.md`.
