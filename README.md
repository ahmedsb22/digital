# SmartDesk — le support IT qui répond avant d'ouvrir un ticket

**Plateforme microservices de support informatique augmentée par l'IA** : un assistant
RAG qui répond **uniquement à partir des procédures internes**, cite ses sources, crée
un ticket quand il le faut, et mesure le coût réel de chaque appel LLM.

Projet de fin d'études — architecture **5 services Spring Boot + 1 service IA FastAPI**,
**PostgreSQL 16 / pgvector**, **React 18**, **Kafka**, **dbt**, **MLflow**, le tout
dockerisé, testé et observable.

[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.2.5-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![Java](https://img.shields.io/badge/Java-21-orange?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.11-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Kafka](https://img.shields.io/badge/Kafka-3.9-231F20?logo=apachekafka&logoColor=white)](https://kafka.apache.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows)

> **Documentation complète** : [documentation/](documentation/README.md) — architecture,
> workflows, scénarios, diagrammes de classes, de séquences et de cas d'utilisation,
> API, sécurité, exploitation, RAG, MLOps et glossaire.
>
> **Audit technique historisé** : [AUDIT.md](AUDIT.md) · **Démo guidée** : [DEMO.md](DEMO.md)
> · **Guide de test** : [TESTING.md](TESTING.md) · **Commandes** : [COMMANDES.md](COMMANDES.md)

---

## Sommaire

- [1. Le problème](#1-le-problème)
- [2. La réponse SmartDesk](#2-la-réponse-smartdesk)
- [3. Fonctionnalités](#3-fonctionnalités)
- [4. Architecture](#4-architecture)
- [5. Résultats mesurés](#5-résultats-mesurés)
- [6. Démarrage rapide](#6-démarrage-rapide)
- [7. Parcours de démonstration](#7-parcours-de-démonstration)
- [8. Documentation](#8-documentation)
- [9. Structure du dépôt](#9-structure-du-dépôt)
- [10. Limites assumées](#10-limites-assumées)

---

## 1. Le problème

Dans une entreprise, le support IT répète les mêmes réponses, les procédures dorment dans
des PDF introuvables, et les tickets arrivent mal catégorisés. Résultat : des délais qui
s'allongent, une connaissance qui reste dans la tête de deux ou trois agents, et aucune
visibilité sur le coût des outils d'IA que l'on branche dessus.

| Symptôme | Conséquence |
|---|---|
| Les procédures sont dispersées (PDF, DOCX, wiki) | Les collaborateurs redemandent, les agents re-répondent |
| Les questions sont mal formulées | Une recherche par mots-clés rate la réponse |
| Les tickets sont mal classés | Mauvaise priorisation, temps de résolution en hausse |
| Les LLM sont utilisés « au feeling » | Coûts invisibles, réponses non traçables, hallucinations |
| Aucun historique exploitable | Impossible de prouver le ROI ou de détecter une dérive |

## 2. La réponse SmartDesk

SmartDesk relie **la connaissance**, **le ticket** et **la mesure** dans un seul produit :

1. **L'assistant cherche** dans les documents internes indexés (RAG avancé).
2. **Il répond avec des preuves** : chaque affirmation renvoie à `[S1]`, `[S2]`… et à
   l'extrait source.
3. **Il agit** : un agent peut créer un vrai ticket via *function calling*.
4. **Il s'abstient** quand il ne sait pas, et propose alors un ticket.
5. **Il mesure** : chaque appel LLM journalise tokens, latence, fournisseur et coût en
   dollars, exploités dans un dashboard ROI/FinOps.

## 3. Fonctionnalités

| Domaine | Ce qui est livré |
|---|---|
| **Authentification** | Inscription, connexion JWT HS256, rôles `COLLABORATOR` / `AGENT` / `ADMIN`, BCrypt, désactivation de compte, reset par e-mail |
| **Tickets** | Création, filtres, affectation, statuts `OPEN → IN_PROGRESS → RESOLVED → CLOSED`, priorités, commentaires éditables, pièces jointes (10 Mo), statistiques, suppression admin |
| **Base de connaissances** | Import PDF / DOCX / TXT / MD / HTML, découpage, vectorisation, réindexation, téléchargement, édition des métadonnées, suppression |
| **Assistant RAG** | Recherche hybride, réécriture de requête, reranking, réponse sourcée, historique de conversation, feedback, streaming SSE |
| **Agent IA** | `POST /api/ai/agent/chat` : le LLM choisit l'outil `create_ticket`, le service exécute l'action réelle, puis reformule le résultat |
| **Classifieur ML** | TF-IDF + régression logistique **calibrée**, **abstention** sous 0,6 de confiance → `OTHER` + validation humaine |
| **Notifications** | Événements Kafka `ticket-events` + repli HTTP interne, compteur de non-lues, lecture unitaire ou globale |
| **FinOps / ROI** | Journal `llm_calls` (tokens, coût, latence, repli), vue temps réel `v_roi_daily`, mart dbt `mart_roi_daily`, dashboard React |
| **Observabilité** | Zipkin (traces), Prometheus (métriques HTTP/JVM/LLM), Grafana, healthchecks, readiness |
| **Qualité** | JUnit 5 + MockMvc, Testcontainers, E2E 30/30, `full_check` 44/44, DeepEval 15/15, `pip-audit`, `npm audit`, Trivy, SBOM CycloneDX |
| **Déploiement** | Docker Compose (profils `core`, `data`, `observability`, `ollama`), manifestes Kubernetes, ArgoCD, images GHCR |

## 4. Architecture

```mermaid
flowchart TB
    Browser["Navigateur"] --> FE["Frontend React 18<br/>Vite en dev · nginx en Docker"]
    FE -->|"/api/*"| GW["API Gateway<br/>Spring Cloud Gateway WebFlux<br/>JWT · CORS · routage"]

    GW --> AUTH["auth-service<br/>comptes · JWT · rôles"]
    GW --> TICKET["ticket-service<br/>tickets · commentaires · pièces jointes"]
    GW --> KB["knowledge-base-service<br/>documents · ingestion"]
    GW --> NOTIF["notification-service<br/>notifications"]
    GW --> AI["ai-assistant-service<br/>FastAPI · RAG · agent · ML"]

    AUTH --> DBA[("auth_db")]
    TICKET --> DBT[("ticket_db")]
    KB --> DBK[("kb_db")]
    NOTIF --> DBN[("notification_db")]
    AI --> DBAI[("ai_db<br/>pgvector · HNSW")]
    AI --> DW[("smartdesk_dw<br/>dbt · marts")]

    TICKET -.->|"ticket-events"| KAFKA[["Kafka 3.9"]]
    KAFKA -.->|"consommation"| NOTIF
    TICKET -->|"HTTP interne"| AI
    TICKET -->|"HTTP interne"| NOTIF
    KB -->|"ingestion"| AI
    AI --> LLM["Groq · DeepInfra · Ollama<br/>passerelle + disjoncteur"]
    KB --> REDIS[("Redis<br/>cache 60 s")]
    GW --> ZIPKIN["Zipkin"]
    GW --> PROM["Prometheus / Grafana"]
```

**Décisions structurantes**

- **Une base par service** (`auth_db`, `ticket_db`, `kb_db`, `notification_db`, `ai_db`,
  `smartdesk_dw`) : frontières explicites, migrations indépendantes (Flyway / SQL
  versionné), aucun couplage par jointure inter-services.
- **Un seul point d'entrée** : le gateway valide le JWT puis **écrase** les en-têtes
  `X-User-Id`, `X-User-Email`, `X-User-Name`, `X-User-Role`, `X-User-Department`. Les
  services métier ne sont pas exposés publiquement.
- **Le service IA est le seul à connaître pgvector** ; le service KB reste la source de
  vérité des métadonnées documentaires.
- **Dégradation maîtrisée** : si Ollama tombe, les embeddings basculent sur un repli
  déterministe `hash:1024` et les chunks sont automatiquement réindexés ; si tous les
  fournisseurs LLM échouent, l'assistant renvoie le meilleur extrait documentaire au lieu
  d'une erreur 500.
- **Idempotence** : Kafka peut redélivrer un événement, l'`eventId` sert directement
  d'identifiant de notification (aucun doublon).

### Stack et ports

| Composant | Port hôte | Technologie |
|---|---|---|
| Frontend | `3000` | React 18, Vite, nginx |
| API Gateway | `8088` (`8085` en local) | Spring Boot 3.2.5, Spring Cloud Gateway (WebFlux) |
| auth-service | `8081` | Spring Boot, JPA, Flyway, jjwt |
| ticket-service | `8082` | Spring Boot, JPA, Flyway, Resilience4j |
| knowledge-base-service | `8083` | Spring Boot, JPA, Flyway, stockage disque |
| notification-service | `8084` | Spring Boot, JPA, Kafka |
| ai-assistant-service | `8001` | FastAPI, psycopg, pgvector, httpx |
| PostgreSQL | `5433` | PostgreSQL 16 + pgvector |
| Kafka | `9092` | Apache Kafka 3.9.1 (KRaft) |
| Redis | `6379` | Redis 7 |
| Ollama | `11435` | `mxbai-embed-large`, `qwen2.5-coder:1.5b` |
| Zipkin / Prometheus / Grafana | `9411` / `9091` / `3001` | Micrometer, Brave, Prometheus, Grafana |

## 5. Résultats mesurés

### RAG — paraphrases difficiles (15 questions, `top_k = 5`)

| Stratégie | hit@1 | hit@5 | MRR | précision@5 |
|---|---|---|---|---|
| Baseline (Naive RAG) | 38 % | 88 % | 0,625 | 0,450 |
| **Advanced (réécriture + rerank)** | **88 %** | **100 %** | **0,906** | **0,625** |

Gain : **+50 points de hit@1** et **+0,281 de MRR** sur les questions mal formulées.
Coût : la réécriture LLM ajoute environ 5 à 7 s par question sur CPU ; le rerank hybride
ne coûte que ~4 ms.

### Classifieur de tickets — honnêteté avant tout

| Jeu | Taille | F1 macro | Accuracy |
|---|---|---|---|
| Synthétique (split 20 %) | 300 test / 1 500 | 1,000 | 1,000 |
| **Réel écrit à la main** | **49** | **0,702** | **0,653** |

L'écart **+0,298** est assumé et documenté : le jeu synthétique est templatisé et
surestime la performance. 7 tickets sur 49 sont volontairement **abstenus** (`OTHER`)
plutôt que mal classés. Dérive mesurée : **PSI = 0,0017 → stable**.

### Qualité logicielle

| Vérification | Résultat |
|---|---|
| Tests JUnit 5 + MockMvc (PostgreSQL réel) | 11/11 |
| Scénario E2E via gateway | 30/30 |
| `full_check.py` étendu | 44/44 |
| DeepEval (citations, mots-clés, longueur) | 15/15 |
| Audit npm | 0 vulnérabilité |
| SBOM | CycloneDX 1.6, 156 composants |

## 6. Démarrage rapide

### Option A — tout Docker (recommandé)

```bash
cp .env.example .env          # renseigner les secrets
docker compose --profile core up -d --build
docker compose ps             # attendre que les services soient healthy
```

| URL | Service |
|---|---|
| <http://localhost:3000> | Frontend |
| <http://localhost:8088> | API Gateway |
| <http://localhost:8001/docs> | Swagger du service IA |
| <http://localhost:8081/swagger-ui.html> … `8084` | Swagger des services métier |

Avec Ollama dans Docker (premier démarrage plus long, ~7 Go de disque) :

```bash
docker compose -f docker-compose.yml -f docker-compose.ollama.yml \
  --profile core --profile ollama up -d --build
docker compose logs -f ollama-pull   # attendre « Modèles prêts. »
```

### Option B — mode natif (sans Docker)

Prérequis : JDK 21, Maven 3.9+, Node 20+, Python 3.11+, Ollama.

```bash
python -m venv .venv
.venv/Scripts/pip install -r ai-service/requirements.txt pgserver
.venv/Scripts/python scripts/dev_db.py
mvn -DskipTests package
bash scripts/run-local.sh
```

| URL | Service |
|---|---|
| <http://localhost:3000> | Frontend |
| <http://localhost:8085> | API Gateway |
| <http://localhost:8000/docs> | Swagger IA |

Arrêt : `bash scripts/stop-local.sh`.

### Comptes de démonstration

| Rôle | Email | Mot de passe |
|---|---|---|
| ADMIN | `admin@smartdesk.io` | `Admin@12345` |
| AGENT | `agent@smartdesk.io` | `Agent@12345` |
| COLLABORATOR | `sara.benali@smartdesk.io` | `User@12345` |

> Ces comptes sont créés au premier démarrage par le `DataSeeder`. En production :
> désactiver le seeder, changer les mots de passe et fournir `JWT_SECRET` /
> `INTERNAL_TOKEN` par l'environnement.

### Démo publique

Un tunnel Cloudflare peut exposer le frontend sans compte :
`bash scripts/serve-public.sh`. L'URL courante est écrite dans `.run/tunnel.url` ;
elle change à chaque recréation du tunnel. Pour un lien stable, voir
[documentation/13-deploiement-exploitation.md](documentation/13-deploiement-exploitation.md).

## 7. Parcours de démonstration

| Étape | Action | Ce qu'il faut regarder |
|---|---|---|
| 1 | Connexion `admin@smartdesk.io` | JWT, rôles, dashboard |
| 2 | Créer un ticket ambigu | Le classifieur propose `OTHER` (abstention), pas une fausse certitude |
| 3 | Demander « Comment se connecter au VPN ? » | Réponse sourcée `[S1]`, `[S2]`, streaming |
| 4 | Demander « Crée un ticket pour mon écran cassé » | L'agent appelle `create_ticket` et renvoie une vraie référence |
| 5 | Ouvrir **ROI & FinOps** | Tokens, coût USD, valeur nette, latence |
| 6 | Ouvrir `docs/models/classification_report.md` | F1 synthétique vs F1 réel, écart expliqué |

Le script complet est dans [DEMO.md](DEMO.md).

## 8. Documentation

| Document | Contenu |
|---|---|
| [documentation/README.md](documentation/README.md) | Hub, parcours de lecture, index des diagrammes |
| [01 — Vue d'ensemble](documentation/01-vue-ensemble.md) | Problème, promesse, acteurs, périmètre, KPI |
| [02 — Architecture](documentation/02-architecture.md) | Contexte, conteneurs, composants, communication, déploiement |
| [03 — Workflows](documentation/03-workflows.md) | 11 workflows complets, de l'upload au ROI |
| [04 — Scénarios](documentation/04-scenarios.md) | Scénarios de bout en bout avec critères d'acceptation |
| [05 — Cas d'utilisation](documentation/05-use-cases.md) | Acteurs, diagramme UML, fiches UC-01 à UC-18 |
| [06 — Séquences](documentation/06-sequences.md) | Login, ticket, RAG, streaming, agent, ingestion… |
| [07 — Classes](documentation/07-classes.md) | Modèle de domaine par service + modules IA |
| [08 — Modèle de données](documentation/08-data-model.md) | ER par base, entrepôt, lineage dbt, migrations |
| [09 — RAG](documentation/09-ia-rag.md) | Chunking, embeddings, HNSW, hybridation, rerank, évaluation |
| [10 — ML & MLOps](documentation/10-ml-mlops.md) | Dataset, calibration, abstention, drift, promotion |
| [11 — API](documentation/11-api.md) | Toutes les routes, rôles, codes, exemples `curl` |
| [12 — Sécurité](documentation/12-securite.md) | JWT, matrice d'accès, menaces, RGPD |
| [13 — Déploiement](documentation/13-deploiement-exploitation.md) | Compose, Kubernetes, CI/CD, observabilité, runbooks |
| [14 — Tests & qualité](documentation/14-tests-qualite.md) | Pyramide de tests, résultats, gates CI |
| [15 — Glossaire](documentation/15-glossaire.md) | Toutes les notions data, ML, RAG, agent, FinOps |

## 9. Structure du dépôt

```text
.
├── ai-service/                 # FastAPI : RAG, agent, embeddings, passerelle LLM, ML
│   ├── app/                    # rag.py, llm_gateway.py, reranker.py, chat_agent.py…
│   └── tests/                  # pytest (passerelle, RAG)
├── common/                     # JWT, rôles, événements, en-têtes partagés
├── services/
│   ├── api-gateway/            # Spring Cloud Gateway (WebFlux)
│   ├── auth-service/           # identité, rôles, reset
│   ├── ticket-service/         # tickets, commentaires, pièces jointes
│   ├── knowledge-base-service/ # documents + ingestion
│   └── notification-service/   # notifications (Kafka + HTTP)
├── frontend/                   # React 18 + Vite (7 pages + login/reset)
├── data-platform/
│   ├── dbt/                    # staging + marts ROI
│   └── ml/                     # entraînement, évaluation, drift
├── models/                     # champion.joblib + champion.json
├── docs/                       # ADR, baseline, model card, datasheet, runbooks
├── deploy/                     # Kubernetes + ArgoCD
├── db/init/                    # création des bases et extensions
├── docker/                     # Dockerfiles + nginx
├── scripts/                    # run, test, éval, tunnel, backup, RGPD
├── documentation/              # documentation complète (ce jeu de fichiers)
└── docker-compose.yml          # profils core / data / observability / ollama
```

## 10. Limites assumées

- **Machine de validation à 4 Go de RAM** : `qwen:latest` (2,3 Go) ne tient pas à côté
  des 5 JVM. Le service bascule alors sur le modèle 1,5 B ou sur un fournisseur API ;
  la génération peut aussi être remplacée par l'extrait documentaire le plus pertinent.
- **Latence CPU** : ~50–60 s par génération locale, ~3 s par recherche. Sur GPU ou via
  Groq, la génération descend autour de 1 s.
- **Précision@5 du RAG** plafonne à 0,625 sur les paraphrases difficiles, à cause des
  fragments voisins d'un même document. Un cross-encoder est disponible en option
  (`RAG_RERANK_MODE=cross_encoder`) mais non activé par défaut (RAM).
- **Le rerank hybride n'est pas un cross-encoder** : il combine BM25, similarité
  vectorielle et titre, ce qui est rapide et déterministe mais moins précis.
- **Classifieur** : français uniquement, 5 catégories, pas de détection d'urgence ; la
  suggestion n'est jamais appliquée sans confirmation humaine.
- **Isolation réseau** : les services comptent sur le réseau Docker et les en-têtes
  internes ; une production exigerait mTLS ou une authentification de service.
- **Secrets de développement** : `JWT_SECRET`, `INTERNAL_TOKEN` et les mots de passe
  PostgreSQL doivent être remplacés ; `.env` n'est jamais commité.
- **Tunnel public** : un Quick Tunnel Cloudflare n'offre aucune garantie de disponibilité
  et change d'URL à chaque redémarrage.

---

<p align="center">
  <strong>SmartDesk</strong> — comprendre la question, citer la preuve, agir, mesurer.<br/>
  <sub>Projet de fin d'études · 2026</sub>
</p>
