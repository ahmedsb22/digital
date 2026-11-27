# SmartDesk — Architecture & technologies

Plateforme **microservices** de support informatique avec **assistant RAG**,
**gouvernance FinOps** (coût des LLM), **entrepôt de données** (dbt) et
**MLOps** (modèle champion de catégorisation, calibré + abstention).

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
   Zipkin :9411 · Prometheus :9091 · Grafana :3001 (observabilité)
   dbt-runner (profil data) → matérialise smartdesk_dw (staging/marts)
```

---

## 2. Composants

### 2.1 Frontend — React + Vite (`frontend/`)
- **React 18**, build **Vite**, CSS sur mesure (thème clair, responsive, accessible).
- Pages : `DashboardPage`, `ChatPage`, `TicketsPage`, `KnowledgePage`, `UsersPage`,
  `RoiPage` (ROI & FinOps), `LoginPage`, `ResetPasswordPage`.
- `api.js` : wrapper `fetch` (JWT, gestion 401, SSE streaming).
- En Docker : build statique servi par **nginx** (`docker/frontend.Dockerfile`).
- Consomme : `/tickets`, `/kb`, `/notifications`, `/auth`, `/ai/chat/stream`,
  `/ai/conversations`, `/ai/feedback`, `/ai/classify`, `/ai/roi/*`.

### 2.2 API Gateway — Spring Cloud Gateway (`services/api-gateway`)
- **Spring Boot 3.2.5**, **Spring Cloud Gateway (WebFlux, réactif)**.
- Routes `/api/auth|tickets|kb|notifications|ai/**`.
- **JWT** (commun `common`), **CORS**, `DedupeResponseHeader`.
- Swagger UI : `/swagger-ui.html` (springdoc webflux).

### 2.3 Services métier — Spring Boot MVC (`services/*`)
- **auth-service** : comptes, rôles (COLLABORATOR/AGENT/ADMIN), JWT, reset SMTP.
- **ticket-service** : tickets, commentaires, pièces jointes, audit, **enum invalide → 400**.
- **knowledge-base-service** : documents, ingestion, chunking, indexation pgvector.
- **notification-service** : notifications (Kafka + HTTP), non-lus.
- **common** : JWT, rôles, événements, en-têtes de sécurité.
- **Flyway** pour les migrations SQL de chaque base.

### 2.4 Service IA — FastAPI (`ai-service/`)
- **FastAPI** (Python 3.11), `uvicorn`, `psycopg` (pgvector).
- **RAG** : ingestion (PDF/DOCX/TXT), chunking, embeddings, recherche hybride,
  re-ranking, génération sourcée (`[S1]`, `[S2]`…).
- **Passerelle LLM** (`llm_gateway.py`) : registre YAML (Groq, DeepInfra, Ollama),
  disjoncteur, bascule, JSON/tools/streaming.
- **Embeddings** : `mxbai-embed-large` via Ollama (IP hôte auto), repli `hash:1024`.
- **Classifieur ML** : `POST /api/ai/classify` (champion calibré + **abstention**).
- **FinOps** : `pricing.py` calcule `cost_usd` par appel (tokens × prix).
- **Migrations** : versionnées façon Flyway (`V1/V2/V3`) + `v_roi_daily` (garantie).
- **Readiness** : `/api/ai/ready` (DB + modèle).
- **Observabilité** : Prometheus (`metrics.py`), health, pas de prompt stocké.

### 2.5 Données — PostgreSQL 16 + pgvector (`postgres`)
- Image `pgvector/pgvector:pg16`.
- **6 bases** : `auth_db`, `ticket_db`, `kb_db`, `notification_db`, `ai_db`, `smartdesk_dw`.
- `postgres-init` : crée les bases + extensions `vector` (ai_db) et `dblink` (DW).

### 2.6 Entrepôt — dbt (`data-platform/`)
- **dbt-postgres**, profils paramétrés (env/vars), schémas `staging` (vues) + `marts` (tables).
- `stg_llm_calls`, `stg_tickets` (via `dblink`), `mart_roi_daily`.
- Test qualité `assert_positive_roi`.
- **dbt-runner** (profil `data`) : ordonnanceur léger (attente TCP bornée, boucle horaire).

### 2.7 MLOps (`data-platform/ml/`)
- `train.py` : TF-IDF + **LogisticRegression calibré** (CalibratedClassifierCV) +
  **abstention** (sous seuil → `OTHER`), **MLflow** (file:./mlruns).
- Évaluation **honnête** : split stratifié + **5-fold CV** (synthétique, borne haute)
  ET **jeu réel** `eval_manual.csv` (F1 réel).
- Artefacts : `models/champion.joblib` + `champion.json` (dataset_sha, real_f1, seuil).
- Rapports : `docs/models/classification_report.md`, `model_card.md`.
- `scripts/eval_ml.py` : évaluation réelle à seuil bloquant (CI `ml-eval`).
- `drift.py` : dérive (Evidently ou **PSI** numpy).

### 2.8 Bus d'événements — Kafka (`kafka`)
- **Kafka 3.9.1** (KRaft), `kafka-init` (topics).
- Événements ticket → notifications, audit.

### 2.9 Cache — Redis (`redis`)
- Cache (`CACHE_TYPE=simple|redis`), health Redis désactivable.

### 2.10 Observabilité
- **Zipkin** (traces, `micrometer-tracing-bridge-brave`).
- **Prometheus** (`/actuator/prometheus`, `llm_cost_usd_total`, `llm_tokens_total`).
- **Grafana** : dashboards (Prometheus + **PostgreSQL**), dont **ROI & FinOps**.

---

## 3. Flux fonctionnels
- **Login** : frontend → gateway → auth-service (JWT).
- **Ticket** : frontend → gateway → ticket-service (validation, audit) → Kafka → notification-service.
- **Chat RAG** : frontend (SSE) → gateway → IA : pgvector → (rewrite/rerank) → génération sourcée → `llm_calls` (tokens + `cost_usd`).
- **ROI** : frontend → IA `/api/ai/roi/*` → `v_roi_daily` (temps réel) ; `mart_roi_daily` (dbt).
- **Classifieur** : frontend/ticket → IA `/api/ai/classify` → champion (abstention).

---

## 4. Gouvernance FinOps & ROI (ADR 0004/0005)
- Chaque appel LLM journalisé (`llm_calls`) avec **tokens** + **`cost_usd`** (`pricing.py`).
- **`v_roi_daily`** (ai_db) : temps réel (coûts, tokens, feedback, valeur nette).
- **`mart_roi_daily`** (smartdesk_dw) : historique avec tickets (dbt).
- Métriques Prometheus `llm_cost_usd_total`, `llm_tokens_total`, `llm_requests_total`.

---

## 5. CI/CD (`.github/workflows/`)
- **ci.yml** : backend (mvn verify), IA (compile + pip-audit), **ml-eval** (F1 réel bloquant),
  frontend (build), Trivy (non bloquant), manifestes (kubeconform), **rag-eval** (bloquant).
- **images.yml** : build & push des images vers **GHCR** (java, frontend, ai).
- **eval.yml** : **DeepEval** (score RAG, seuil bloquant).
- **Déploiement** : `deploy/` (Terraform, Kubernetes, ArgoCD).

---

## 6. Tests
- **Testcontainers** (ticket-service : enum 400, création 201) + unitaires
  (`ApiExceptionHandler`, `JwtService`).
- **ML** : `scripts/eval_ml.py` (F1 réel ≥ 0.65) en CI.
- **RAG** : `eval_rag.py` (hit@5 ≥ 0.3) + DeepEval.
- **Scripts** : `check_stack.sh`, `smoke_test.sh`, `full_check.py`, `e2e_test.py`,
  `ui_check.py`, `load_test.py` (voir `COMMANDES.md` §9).

---

## 7. Sécurité
- JWT/INTERNAL_TOKEN non triviaux (dev), rotation documentée (`.env.example`).
- Secrets non commités (`.env` ignoré), `.env.example` fourni.
- Enum invalide → 400, validation d'entrées, pas de prompt LLM stocké.

---

## 8. Technologies (synthèse)

| Couche | Technologies |
|---|---|
| Frontend | React 18, Vite, CSS, nginx |
| Gateway | Spring Boot 3.2.5, Spring Cloud Gateway (WebFlux), JWT |
| Services | Spring Boot 3.2.5 (MVC), Spring Data JPA, Flyway, Validation |
| IA | Python 3.11, FastAPI, uvicorn, psycopg, pgvector, httpx |
| LLM | Groq, DeepInfra, Ollama (qwen2.5-coder, mxbai-embed-large) |
| ML | scikit-learn (calibré), MLflow, pandas, joblib, Evidently/PSI |
| Données | PostgreSQL 16 + pgvector, dbt-postgres, dblink |
| Event/Cache | Kafka 3.9.1 (KRaft), Redis |
| Observabilité | Zipkin, Prometheus, Grafana |
| CI/CD | GitHub Actions, GHCR, Trivy, kubeconform, Terraform, ArgoCD |
| Build | Maven (Java 21), Docker Compose (profils) |

---

## 9. Profils Docker Compose
- **core** : Postgres + 5 services + IA + frontend.
- **data** : dbt-runner (+ Metabase optionnel) — Postgres inclus.
- **observability** : Zipkin + Prometheus + Grafana (à la demande).
- **ollama** : Ollama en conteneur (sinon hôte).

## 10. Ports (hôte)
`3000` frontend · `8088` gateway · `8081-8084` services · `8001` IA ·
`5433` Postgres · `9092` Kafka · `11435` Ollama · `6379` Redis ·
`9411` Zipkin · `9091` Prometheus · `3001` Grafana · `3030` Metabase (option).

## 11. ML & qualité (soutenance)
- Classifieur **calibré + abstention** ; évaluation **synthétique vs réelle** (F1 réel bloquant, `ml-eval`).
- Rapports : `docs/models/classification_report.md`, `model_card.md` ; démo : `DEMO.md` ; plan : `20.md`.