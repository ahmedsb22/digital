# 02 — Architecture

## 1. Style architectural

SmartDesk applique un **style microservices** avec quatre principes non négociables :

| Principe | Mise en œuvre | Bénéfice |
|---|---|---|
| **Point d'entrée unique** | `api-gateway` (Spring Cloud Gateway, WebFlux) | Sécurité centralisée, CORS, routage, un seul port public |
| **Une base par service** | 5 bases applicatives + 1 entrepôt | Frontières de domaine, migrations indépendantes |
| **Identité propagée, jamais revalidée** | En-têtes `X-User-*` écrasés par le gateway | Pas de duplication de la logique JWT |
| **Dégradation gracieuse** | Disjoncteurs, repli d'embeddings, extrait documentaire | Le cœur métier reste disponible |

Le système est **synchrone pour les parcours utilisateur** (HTTP/REST, SSE) et
**asynchrone pour les effets de bord** (Kafka pour les notifications). Les appels
internes synchrones entre services sont protégés par un jeton partagé
(`INTERNAL_TOKEN`) ou par une identité technique stable.

## 2. Diagramme de contexte

```mermaid
flowchart LR
    U["Collaborateur<br/>Agent<br/>Administrateur"] -->|"HTTPS / JSON / SSE"| SD["SmartDesk<br/>plateforme de support"]

    SD -->|"contexte + prompt"| LLM["Fournisseur LLM<br/>Groq · DeepInfra · Ollama"]
    SD -->|"SMTP"| MAIL["Serveur e-mail<br/>reset de mot de passe"]
    SD -->|"traces"| ZIP["Zipkin"]
    SD -->|"métriques"| PROM["Prometheus"]
    PROM --> GRAF["Grafana"]
    SD -->|"exports"| DW["Entrepôt<br/>smartdesk_dw"]
    SD -->|"tunnel"| NET["Cloudflare / ngrok<br/>démo publique"]
    NET --> U
```

**Frontières**

- Ce qui entre : questions, tickets, documents, feedback, commandes d'administration.
- Ce qui sort : réponses citées, notifications, métriques, coûts, rapports.
- Ce qui ne sort **jamais** : mots de passe, hash, clés API, corpus complet, prompts
  stockés (ils ne le sont pas).

## 3. Diagramme de conteneurs

```mermaid
flowchart TB
    subgraph Client["Client"]
        FE["Frontend React 18<br/>Vite · nginx<br/>:3000"]
    end

    subgraph Edge["Bordure"]
        GW["API Gateway<br/>WebFlux · JWT · CORS<br/>:8088"]
    end

    subgraph Core["Services métier"]
        AUTH["auth-service<br/>:8081"]
        TICKET["ticket-service<br/>:8082"]
        KB["knowledge-base-service<br/>:8083"]
        NOTIF["notification-service<br/>:8084"]
    end

    subgraph Intelligence["Service IA"]
        AI["ai-assistant-service<br/>FastAPI · :8001"]
    end

    subgraph Data["Données"]
        PG[("PostgreSQL 16<br/>+ pgvector")]
        KAFKA[["Kafka 3.9<br/>ticket-events"]]
        REDIS[("Redis 7<br/>cache")]
        FILES[("Volume documents<br/>+ pièces jointes")]
        DW[("smartdesk_dw<br/>staging + marts")]
    end

    subgraph Ops["Observabilité"]
        ZIP["Zipkin"]
        PROM["Prometheus"]
        GRAF["Grafana"]
    end

    LLM["Groq / DeepInfra / Ollama"]

    FE -->|"/api/*"| GW
    GW --> AUTH
    GW --> TICKET
    GW --> KB
    GW --> NOTIF
    GW --> AI

    AUTH --> PG
    TICKET --> PG
    KB --> PG
    NOTIF --> PG
    AI --> PG
    AI --> DW

    TICKET -.->|"publie"| KAFKA
    KAFKA -.->|"consomme"| NOTIF
    TICKET -->|"HTTP interne"| NOTIF
    TICKET -->|"suggestion / classif."| AI
    KB -->|"ingestion"| AI
    KB --> FILES
    TICKET --> FILES
    KB --> REDIS
    AI --> LLM

    GW -.-> ZIP
    AUTH -.-> PROM
    TICKET -.-> PROM
    KB -.-> PROM
    NOTIF -.-> PROM
    AI -.-> PROM
    PROM --> GRAF
```

## 4. Composants détaillés

### 4.1 API Gateway

```mermaid
flowchart LR
    REQ["Requête entrante"] --> PUB{"Route publique ?"}
    PUB -->|"oui"| PASS["Transmission directe"]
    PUB -->|"non"| TOKEN{"Bearer présent ?"}
    TOKEN -->|"non"| E401["401 JSON"]
    TOKEN -->|"oui"| VERIFY["Vérification HS256"]
    VERIFY -->|"invalide"| E401
    VERIFY -->|"valide"| STRIP["Suppression des en-têtes X-User-* du client"]
    STRIP --> SET["Injection X-User-Id / Email / Name / Role / Department"]
    SET --> ROUTE["Routage vers le service"]
    ROUTE --> RESP["Réponse"]
```

- Routes publiques : `POST /api/auth/login`, `POST /api/auth/register`,
  `POST /api/auth/password-reset/*`, `GET /actuator/health`, `OPTIONS`.
- Les routes `/api/auth/internal/**` sont **bloquées** au niveau du gateway.
- Un `DedupeResponseHeader` évite les doublons d'en-têtes CORS.

### 4.2 ticket-service

```mermaid
flowchart TB
    CTRL["TicketController"] --> SVC["TicketService"]
    CTRL --> ATT["TicketAttachmentService"]
    SVC --> REPO["TicketRepository"]
    SVC --> CREPO["TicketCommentRepository"]
    SVC --> AUDIT["AuditRecorder"]
    SVC --> NOTIF["TicketNotifier"]
    SVC --> AI["AiClient"]
    NOTIF --> HTTP["HttpTicketNotifier"]
    NOTIF --> KAFKA["KafkaTicketNotifier"]
    AUDIT --> KAFKA2["AuditEventPublisher"]
    AI -->|"Resilience4j"| AISVC["ai-assistant-service"]
    HTTP -->|"INTERNAL_TOKEN"| NSVC["notification-service"]
```

- `AiClient` et `NotificationClient` sont protégés par `@Retry` + `@CircuitBreaker`.
- Si l'IA est indisponible, la création de ticket **réussit quand même** (repli non
  bloquant).
- Les énumérations invalides (`category`, `priority`, `status`) renvoient **400**, pas 500.

### 4.3 ai-assistant-service

```mermaid
flowchart TB
    API["main.py<br/>routes FastAPI"] --> RAG["rag.py<br/>pipeline"]
    API --> AGENT["chat_agent.py<br/>function calling"]
    RAG --> CHUNK["chunking.py"]
    RAG --> PARSE["parsing.py"]
    RAG --> EMB["embeddings.py"]
    RAG --> RW["query_rewriting.py"]
    RAG --> RR["reranker.py"]
    RAG --> LLM["llm.py<br/>client de haut niveau"]
    LLM --> GW["llm_gateway.py<br/>registre + disjoncteur"]
    GW --> PROV["OpenAIProvider<br/>OllamaProvider"]
    RAG --> DB["db.py<br/>migrations + vues"]
    API --> PRICE["pricing.py<br/>coût FinOps"]
    API --> METRICS["metrics.py<br/>Prometheus"]
    AGENT --> TOOLS["tools.py<br/>create_ticket"]
```

**Séparation des responsabilités**

- `rag.py` orchestre, mais ne connaît ni HTTP ni fournisseur.
- `llm_gateway.py` est le seul à parler aux fournisseurs.
- `pricing.py` ne fait que convertir des tokens en dollars.
- `tools.py` est le seul module autorisé à appeler `ticket-service`.

## 5. Matrice de communication

| Source | Destination | Mode | Protection | Idempotence |
|---|---|---|---|---|
| Frontend | Gateway | HTTP/JSON + SSE | JWT Bearer | — |
| Gateway | Services | HTTP | En-têtes `X-User-*` | — |
| ticket-service | ai-assistant-service | HTTP | Réseau interne + timeout | Repli si échec |
| ticket-service | notification-service | HTTP | `INTERNAL_TOKEN` | eventId |
| ticket-service | Kafka | Publication | Broker interne | clé d'événement |
| notification-service | Kafka | Consommation | Groupe `notification-service` | `existsById(eventId)` |
| knowledge-base-service | ai-assistant-service | HTTP multipart | Réseau interne | Upsert par `doc_id` |
| ai-assistant-service | Ollama / API LLM | HTTP | Clé côté serveur | Disjoncteur |
| Prometheus | Tous les services | Scrape | Réseau interne | — |

## 6. Topologies de déploiement

### 6.1 Mode natif (développement, machine 4 Go)

```mermaid
flowchart LR
    P["PostgreSQL local<br/>scripts/dev_db.py"]
    J["5 JVM Spring Boot<br/>8081-8085"]
    PY["FastAPI<br/>:8000"]
    V["Vite dev server<br/>:3000"]
    O["Ollama hôte<br/>:11434"]
    V --> J
    J --> P
    PY --> P
    PY --> O
    J --> PY
```

### 6.2 Docker Compose

```mermaid
flowchart TB
    subgraph Net["Réseau Docker"]
        FE["frontend :80 → 3000"]
        GW["api-gateway :8080 → 8088"]
        S1["auth :8081"]
        S2["ticket :8082"]
        S3["kb :8083"]
        S4["notification :8084"]
        AI["ai :8000 → 8001"]
        PG[("postgres :5432 → 5433")]
        K[["kafka :9092"]]
        R[("redis :6379")]
    end
    FE --> GW
    GW --> S1 & S2 & S3 & S4 & AI
    S1 & S2 & S3 & S4 & AI --> PG
    S2 -.-> K -.-> S4
    S3 --> R
    HOST["Ollama hôte<br/>host.docker.internal:11434"] -.-> AI
```

Profils Compose :

| Profil | Contenu | Quand l'utiliser |
|---|---|---|
| `core` | PostgreSQL, Kafka, 5 services, IA, frontend | Démo, soutenance |
| `data` | `dbt-runner` (+ Metabase optionnel) | Matérialiser l'entrepôt |
| `observability` | Zipkin, Prometheus, Grafana | Diagnostiquer, démontrer l'observabilité |
| `ollama` | Ollama + téléchargement des modèles | Machine sans Ollama hôte |

### 6.3 Kubernetes + ArgoCD

```mermaid
flowchart TB
    subgraph Cluster["Cluster Kubernetes — namespace smartdesk"]
        ING["Ingress"] --> FES["frontend Service"]
        ING --> GWS["gateway Service"]
        GWS --> AUS["auth Service"]
        GWS --> TIS["ticket Service"]
        GWS --> KBS["kb Service"]
        GWS --> NOS["notification Service"]
        GWS --> AIS["ai Service"]
        AUS & TIS & KBS & NOS & AIS --> PGS["postgres Service"]
        TIS -.-> KFS["Kafka Service"]
        KFS -.-> NOS
    end
    GH["GHCR<br/>images :1.0.0"] --> Cluster
    ARGO["ArgoCD"] -->|"synchronise deploy/k8s"| Cluster
    KUST["kustomization.yaml"] --> ARGO
```

Les manifestes couvrent : `namespace`, `configmap`, `secret`, `postgres`, `kafka`, les
5 services, le frontend et l'ingress. `kubeconform -strict` valide les schémas en CI.

## 7. Choix technologiques et alternatives

| Choix | Raison | Alternative écartée |
|---|---|---|
| Spring Boot + Spring Cloud Gateway | Écosystème mature, JWT, actuator, résilience | Node/Express (moins de garde-fous) |
| FastAPI pour l'IA | Python = écosystème ML/RAG, async, OpenAPI auto | Service Java (moins naturel pour scikit-learn) |
| PostgreSQL + pgvector | Un seul moteur, ACID, HNSW, SQL | Qdrant/Weaviate/Milvus (service en plus) |
| Kafka | Découplage ticket → notification, rejouabilité | RabbitMQ (équivalent, moins « log ») |
| Redis | Cache 60 s, optionnel | Cache mémoire seul (perdu au redémarrage) |
| dbt | SQL testable, lineage, marts auditables | Spark (surdimensionné pour 4 Go) |
| MLflow file-store | Reproductible hors ligne | Serveur MLflow + base (600 Mo) |
| TF-IDF + LogReg | Interprétable, rapide, calibré | BERT (lourd, moins explicable) |

## 8. Modes de défaillance et réponses

| Panne | Impact | Réponse du système |
|---|---|---|
| Ollama indisponible | Plus d'embeddings/LLM locaux | Repli `hash:1024` + réindexation automatique ; réponse = extrait documentaire |
| Fournisseur LLM en 429/402/5xx | Génération impossible | Bascule vers le fournisseur suivant, disjoncteur après 3 échecs |
| Tous les LLM en panne | Pas de génération | `LLMUnavailable` → extrait le plus pertinent + avertissement |
| ticket-service indisponible | Pas de création de ticket | Le frontend affiche l'erreur ; l'assistant reste utilisable |
| notification-service indisponible | Pas de notification | L'appel est court-circuité, le ticket est créé |
| Kafka indisponible | Pas de notification asynchrone | Repli HTTP interne si configuré |
| PostgreSQL indisponible | Tout s'arrête | `/ready` renvoie `false`, Kubernetes ne route pas |
| Redis indisponible | Cache indisponible | `CACHE_TYPE=simple` en mémoire |
| Disque plein (documents) | Upload impossible | Erreur 400/507 explicite, pas de corruption d'index |

## 9. Ports et variables

| Variable | Rôle | Défaut |
|---|---|---|
| `GATEWAY_HOST_PORT` | Port hôte du gateway | `8088` |
| `AI_HOST_PORT` | Port hôte du service IA | `8001` |
| `POSTGRES_HOST_PORT` | Port hôte PostgreSQL | `5433` |
| `JWT_SECRET` | Signature HS256 | valeur de dev à remplacer |
| `INTERNAL_TOKEN` | Appels ticket → notification | valeur de dev à remplacer |
| `RAG_STRATEGY` | `baseline` ou `advanced` | `advanced` |
| `RAG_RERANK_MODE` | `hybrid`, `llm`, `cross_encoder` | `hybrid` |
| `LLM_PROVIDER` | `auto`, `api`, `ollama` | `auto` |
| `CACHE_TYPE` | `simple` ou `redis` | `simple` |
| `TRACING_ENABLED` | Envoi des traces Zipkin | `false` en Docker |

## 10. Décisions associées

- [ADR 0001 — Microservices et base par service](../docs/adr/0001-architecture-microservices.md)
- [ADR 0002 — RAG avancé](../docs/adr/0002-rag-avance.md)
- [ADR 0003 — Passerelle LLM](../docs/adr/0003-passerelle-llm.md)
- [ADR 0004 — Entrepôt PostgreSQL + dbt](../docs/adr/0004-entrepot-postgres-dbt.md)
- [ADR 0005 — MLOps et alias champion](../docs/adr/0005-mlops-mlflow-aliases.md)
- [ADR 0006 — Cross-encoder optionnel](../docs/adr/0006-rerank-cross-encoder-optionnel.md)
