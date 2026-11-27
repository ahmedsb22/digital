# SmartDesk — Architecture & technologies

Plateforme **microservices** de support informatique avec **assistant RAG**,
**gouvernance FinOps** (coût des LLM), **entrepôt de données** (dbt) et
**MLOps** (modèle champion de catégorisation).

---

## 1. Vue d'ensemble

```
                    ┌──────────────────────────┐
   Navigateur  ───▶ │  Frontend React (Vite)    │  :3000 (nginx en Docker)
                    └────────────┬─────────────┘
                                 │ /api/*
                    ┌────────────▼─────────────┐
                    │  API Gateway (Spring      │  :8088  (WebFlux, JWT, CORS)
                    │  Cloud Gateway, reactive) │
                    └───┬────┬────┬────┬────┬───┘
          /api/auth   │    │    │    │    │
        ┌─────────────▼┐ ┌─▼────▼─┐ ┌▼────────┐ ┌▼───────────┐
        │ auth-service │ │ ticket │ │ kb-svc  │ │ notif-svc  │  :8081-8084
        │ (Spring MVC) │ │ -svc   │ │ (MVC)   │ │ (MVC)      │
        └──────┬───────┘ └───┬────┘ └────┬────┘ └─────┬──────┘
               │             │           │            │
               └─────────────┴─────┬─────┴────────────┘
                                 │
                    ┌────────────▼─────────────┐
                    │  PostgreSQL 16 + pgvector │  :5433
                    │  6 bases (auth/ticket/kb/  │
                    │  notif/ai + smartdesk_dw) │
                    └────────────┬─────────────┘
                                 │
                    ┌────────────▼─────────────┐
                    │  Service IA (FastAPI)     │  :8001
                    │  RAG, passerelle LLM,     │
                    │  embeddings, classifieur  │
                    └──────┬───────────┬────────┘
                           │           │
                    ┌──────▼─────┐ ┌───▼────────────┐
                    │ Ollama     │ │ LLM externes   │ Groq / DeepInfra
                    │ (mxbai)    │ │ (fallback)     │
                    └────────────┘ └────────────────┘

   Kafka :9092 (événements)   Redis :6379 (cache)
   Zipkin :9411 · Prometheus :9090 · Grafana :3001 (observabilité)
   dbt-runner (profil data) → matérialise smartdesk_dw (staging/marts)
```

---

## 2. Composants

### 2.1 Frontend — React + Vite (`frontend/`)
- **React 18**, build **Vite**, styles CSS sur mesure (thème clair, responsive).
- Pages : `DashboardPage`, `ChatPage`, `TicketsPage`, `KnowledgePage`, `UsersPage`,
  `RoiPage` (ROI & FinOps), `LoginPage`, `ResetPasswordPage`.
- `api.js` : wrapper `fetch` (token JWT, gestion 401, SSE pour le streaming).
- En Docker : build statique servi par **nginx** (`docker/frontend.Dockerfile`).

### 2.2 API Gateway — Spring Cloud Gateway (`services/api-gateway`)
- **Spring Boot 3.2.5**, **Spring Cloud Gateway (WebFlux, réactif)**.
- Routes `/api/auth|tickets|kb|notifications|ai/**` vers les services.
- **JWT** (commun `common`), **CORS** (origine frontend), `DedupeResponseHeader`.
- Swagger UI : `/swagger-ui.html` (springdoc webflux).

### 2.3 Services métier — Spring Boot MVC (`services/*`)
- **auth-service** : comptes, rôles (COLLABORATOR/AGENT/ADMIN), JWT, reset SMTP.
- **ticket-service** : tickets, commentaires, pièces jointes, audit, **validation
  d'enum → 400** (HttpMessageNotReadableException), suggestion IA.
- **knowledge-base-service** : documents, ingestion, chunking, indexation pgvector.
- **notification-service** : notifications (Kafka + HTTP), non-lus.
- **common** : JWT, rôles, événements, en-têtes de sécurité (lib partagée).
- **Flyway** pour les migrations SQL de chaque base.

### 2.4 Service IA — FastAPI (`ai-service/`)
- **FastAPI** (Python 3.11), `uvicorn`, `psycopg` (pgvector).
- **RAG** : ingestion (PDF/DOCX/TXT), chunking, embeddings, recherche hybride,
  re-ranking, génération sourcée (`[S1]`, `[S2]`…).
- **Passerelle LLM** (`llm_gateway.py`) : registre YAML (Groq, DeepInfra, Ollama),
  disjoncteur (circuit breaker), bascule, JSON/tools/streaming.
- **Embeddings** : `mxbai-embed-large` via Ollama (résolution auto de l'IP hôte),
  repli déterministe `hash:1024`.
- **Classifieur ML** : `POST /api/ai/classify` (modèle champion scikit-learn).
- **FinOps** : `pricing.py` calcule `cost_usd` par appel (tokens × prix).
- **Migrations** : versionnées façon Flyway (`V1/V2/V3`) + `v_roi_daily`.
- **Observabilité** : Prometheus (`metrics.py`), health, JSON (pas de prompt stocké).

### 2.5 Données — PostgreSQL 16 + pgvector (`postgres`)
- Image `pgvector/pgvector:pg16`.
- **6 bases** : `auth_db`, `ticket_db`, `kb_db`, `notification_db`, `ai_db`,
  `smartdesk_dw` (entrepôt).
- `postgres-init` : crée les bases + extensions `vector` (ai_db) et `dblink` (DW).

### 2.6 Entrepôt — dbt (`data-platform/`)
- **dbt-postgres**, profils paramétrés (env/vars), schémas `staging` (vues) et
  `marts` (tables).
- `stg_llm_calls`, `stg_tickets` (via `dblink`), `mart_roi_daily` (ROI/tickets).
- Test de qualité `assert_positive_roi`.
- **dbt-runner** (profil `data`) : ordonnanceur léger (boucle horaire) qui
  matérialise l'entrepôt. **Metabase** optionnel (profil `data`).

### 2.7 MLOps (`data-platform/ml/`)
- `train.py` : TF-IDF + **LogisticRegression** vs LLM zero-shot, **MLflow**
  (file:./mlruns), registre `champion`/`challenger`.
- Promotion si **F1 ≥ champion + 0,02** ; artefact `models/champion.joblib` +
  `champion.json` (**dataset_sha**).
- `drift.py` : dérive (Evidently ou **PSI** numpy).

### 2.8 Bus d'événements — Kafka (`kafka`)
- **Kafka 3.9.1** (KRaft), `kafka-init` (topics).
- Événements ticket → notifications, audit.

### 2.9 Cache — Redis (`redis`)
- Cache simple/Redis (`CACHE_TYPE`), health Redis désactivable.

### 2.10 Observabilité
- **Zipkin** (traces distribuées, `micrometer-tracing-bridge-brave`).
- **Prometheus** (métriques `/actuator/prometheus`, `llm_cost_usd_total`, etc.).
- **Grafana** (dashboards, datasource Prometheus provisionnée).

---

## 3. Flux fonctionnels

- **Login** : frontend → gateway → auth-service (JWT) → stockage token.
- **Ticket** : frontend → gateway → ticket-service (validation, audit) → Kafka →
  notification-service.
- **Chat RAG** : frontend (SSE) → gateway → IA : recherche pgvector → (rewrite/
  rerank LLM) → génération sourcée → journalisation `llm_calls` (tokens + `cost_usd`).
- **ROI** : frontend → IA `/api/ai/roi/*` → vue `v_roi_daily` (temps réel) ;
  historique complet via `mart_roi_daily` (dbt).
- **Classifieur** : ticket-service/frontend → IA `/api/ai/classify` → champion ML.

---

## 4. Gouvernance FinOps & ROI (ADR 0004/0005)
- Chaque appel LLM est journalisé (`llm_calls`) avec **tokens** et **`cost_usd`**
  (estimé par `pricing.py`, surchargeable via `LLM_PRICING_FILE`).
- **`v_roi_daily`** (ai_db) : agrégat temps réel (coûts, tokens, feedback, valeur
  nette estimée) — créé à chaque démarrage (`_ensure_objects`).
- **`mart_roi_daily`** (smartdesk_dw) : historique avec tickets (dbt).
- Métriques Prometheus `llm_cost_usd_total`, `llm_tokens_total`, `llm_requests_total`.

---

## 5. CI/CD (`.github/workflows/`)
- **ci.yml** : backend (mvn verify), IA (compile + pip-audit), frontend (build),
  Trivy (non bloquant), manifestes (kubeconform), **rag-eval** (retrieval).
- **images.yml** : build & push des images vers **GHCR** (java, frontend, ai).
- **eval.yml** : **DeepEval** (score RAG, seuil bloquant).
- **Déploiement** : `deploy/` (Terraform, Kubernetes, ArgoCD).

---

## 6. Technologies (synthèse)

| Couche | Technologies |
|---|---|
| Frontend | React 18, Vite, CSS, nginx |
| Gateway | Spring Boot 3.2.5, Spring Cloud Gateway (WebFlux), JWT |
| Services | Spring Boot 3.2.5 (MVC), Spring Data JPA, Flyway, Validation |
| IA | Python 3.11, FastAPI, uvicorn, psycopg, pgvector, httpx |
| LLM | Groq, DeepInfra, Ollama (qwen2.5-coder, mxbai-embed-large) |
| ML | scikit-learn, MLflow, pandas, joblib, Evidently/PSI |
| Données | PostgreSQL 16 + pgvector, dbt-postgres, dblink |
| Event/Cache | Kafka 3.9.1 (KRaft), Redis |
| Observabilité | Zipkin, Prometheus, Grafana |
| CI/CD | GitHub Actions, GHCR, Trivy, SonarCloud, kubeconform, Terraform, ArgoCD |
| Build | Maven (Java 21), Docker Compose (profils) |

---

## 7. Profils Docker Compose
- **core** : Postgres + 5 services + IA + frontend.
- **data** : dbt-runner (+ Metabase optionnel) — Postgres inclus.
- **observability** : Zipkin + Prometheus + Grafana.
- **ollama** : Ollama en conteneur (sinon hôte).
- **kafka / monitoring / ml** : services complémentaires.

## 8. Ports (hôte)
`3000` frontend · `8088` gateway · `8081-8084` services · `8001` IA ·
`5433` Postgres · `9092` Kafka · `11435` Ollama · `6379` Redis ·
`9411` Zipkin · `9090` Prometheus · `3001` Grafana · `3030` Metabase (option).