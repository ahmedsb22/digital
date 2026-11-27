# SmartDesk — plateforme de support IT avec assistant RAG

Plateforme microservices de gestion de tickets informatiques, enrichie d'une base de
connaissances vectorielle et d'un assistant conversationnel qui répond **à partir des
documents internes** (RAG), avec citation des sources.

Projet de fin d'études — architecture 5 services Spring Boot + 1 service IA Python,
PostgreSQL/pgvector, frontend React, le tout dockerisable.

> **Audit détaillé** (concept, matrice CRUD, application des clés API, statut des
> briques avancées) : [AUDIT.md](AUDIT.md).
>
> **Guide de validation complet** (commandes WSL, CRUD, RAG, agent, tunnel) : [doc](doc).
> **État validé le 23/11/2026** : 13 conteneurs, 44/44 vérifications API, DeepEval 15/15.

> **Démo publique gratuite** : <https://bush-paradise-unlock-discipline.trycloudflare.com>
> — se connecter avec un compte de démonstration ci-dessous. L'URL courante est toujours
> dans `.run/tunnel.url`. Le tunnel est supervisé (`serve-public.sh`), surveillé par un
> chien de garde (`watchdog-public.sh`) et relancé automatiquement à l'ouverture de
> session Windows (`SmartDesk-AutoStart.vbs` dans le dossier Démarrage) : l'URL ne
> change plus toutes les heures, elle ne change que si le tunnel doit être recréé.
> Pour un lien **définitivement fixe**, voir la section 11 (ngrok avec le domaine
> gratuit **attribué**, tunnel Cloudflare nommé ou VM Oracle).

---

## 1. Fonctionnalités

- **Authentification** : inscription, connexion JWT (HS256), rôles `COLLABORATOR`,
  `AGENT`, `ADMIN`, mots de passe hachés en BCrypt, désactivation de compte.
- **Tickets** : création, liste filtrée par rôle, affectation, changement de statut et de
  priorité, commentaires, statistiques, suppression réservée aux administrateurs.
- **Base de connaissances** : import PDF/DOCX/TXT/MD/HTML, découpage en fragments,
  vectorisation, réindexation, suppression (ADMIN), recherche sémantique, statistiques.
- **Assistant RAG** : réponse générée par LLM à partir des fragments pertinents,
  sources citées (`[S1]`, `[S2]`…), historique de conversation persisté, suggestion de
  réponse pour un ticket.
- **IA agentique** : `POST /api/ai/agent/chat` laisse le LLM choisir un outil
  (`create_ticket`), exécute l'action réelle via `ticket-service`, puis reformule le
  résultat. Modèle dédié : `qwen2.5-coder:1.5b` (capacité `tools`).
- **Notifications** : création automatique à la création/prise en charge d'un ticket,
  compteur de non-lues, marquage lu / tout lu.
- **Frontend React** : tableau de bord, tickets, base de connaissances, assistant,
  administration des utilisateurs.

---

## 2. Architecture

```
                        ┌──────────────────────────┐
                        │  Frontend React (Vite)   │
                        │  dev : 3000 / nginx: 80  │
                        └────────────┬─────────────┘
                                     │ /api/*
                        ┌────────────▼─────────────┐
                        │  api-gateway (8080/8085) │  Spring Cloud Gateway
                        │  JWT → en-têtes X-User-* │  CORS, routage
                        └──┬──────┬──────┬──────┬──┘
             ┌─────────────┘      │      │      └──────────────┐
    ┌────────▼───────┐  ┌────────▼─────┐ ┌─────▼──────────┐ ┌──▼────────────────┐
    │ auth-service   │  │ticket-service│ │ kb-service     │ │notification-service│
    │ 8081 · auth_db │  │8082·ticket_db│ │8083 · kb_db    │ │8084·notification_db│
    └────────────────┘  └──────┬───────┘ └─────┬──────────┘ └────────────────────┘
                               │               │ ingest / search / delete
                               │               ▼
                        ┌──────▼───────────────────────────┐
                        │ ai-assistant-service (FastAPI)   │
                        │ 8000 · ai_db (pgvector, HNSW)    │
                        │ embeddings + LLM via Ollama      │
                        └──────────────────────────────────┘
```

| Composant | Port (local / Docker) | Techno | Base |
|---|---|---|---|
| api-gateway | 8085 / 8080 | Spring Boot 3.2, Spring Cloud Gateway | — |
| auth-service | 8081 | Spring Boot, JPA, Flyway, jjwt | `auth_db` |
| ticket-service | 8082 | Spring Boot, JPA, Flyway | `ticket_db` |
| knowledge-base-service | 8083 | Spring Boot, JPA, Flyway, stockage disque | `kb_db` |
| notification-service | 8084 | Spring Boot, JPA, Flyway | `notification_db` |
| ai-assistant-service | 8000 | FastAPI, psycopg, pgvector | `ai_db` |
| frontend | 3000 | React 18 + Vite | — |
| PostgreSQL | 5432 (Docker) / aléatoire (local) | pgvector | 5 bases |
| Ollama | 11434 | `mxbai-embed-large` (1024 dim), `qwen:latest`, `qwen2.5-coder:1.5b` (agent) | — |

**Choix structurants**

- Une base par service (database-per-service), schémas versionnés par Flyway.
- Le gateway authentifie le JWT puis transmet l'identité aux services via les en-têtes
  `X-User-Id`, `X-User-Name`, `X-User-Role` ; les services ne refont pas la vérification
  du jeton et ne sont pas exposés publiquement en Docker.
- Les appels internes ticket → notification sont protégés par `INTERNAL_TOKEN`.
- Le service IA est le seul à connaître pgvector ; le service KB reste la source de
  vérité des métadonnées documentaires.
- Embeddings `mxbai-embed-large` (1024) et génération `qwen:latest` via Ollama ; un
  fournisseur de repli déterministe (`hash:1024`) permet au service de démarrer sans
  Ollama, avec une qualité de recherche dégradée.

---

## 3. Arborescence

```
.
├── ai-service/                 # FastAPI : ingestion, recherche, chat RAG
│   └── app/                    # main, rag, chunking, embeddings, llm, db, config
├── common/                     # JWT, rôles, en-têtes, gestion d'erreurs partagés
├── services/
│   ├── api-gateway/
│   ├── auth-service/
│   ├── ticket-service/
│   ├── knowledge-base-service/ # + demo-docs/ (5 procédures internes)
│   └── notification-service/
├── frontend/                   # React + Vite
├── db/init/01-databases.sql    # création des 5 bases (Docker)
├── docker/                     # Dockerfiles + nginx.conf
├── docker-compose.yml
├── scripts/
│   ├── dev_db.py               # PostgreSQL local (pgserver) + .run/db.env
│   ├── run-local.sh            # démarre toute la stack hors Docker
│   ├── stop-local.sh
│   ├── e2e_test.py             # scénario de bout en bout (30 vérifications)
│   ├── eval_rag.py             # évaluation du RAG (rappel, MRR, latence)
│   └── tunnel.sh               # tunnel public gratuit (Pinggy)
└── pom.xml                     # reactor Maven
```

---

## 4. Démarrage local (sans Docker)

Prérequis : JDK 21, Maven 3.9+, Node 20+, Python 3.11+, Ollama avec
`mxbai-embed-large`, `qwen:latest` et `qwen2.5-coder:1.5b` (agent).

```bash
# 1. Postgres local + création des bases (écrit .run/db.env)
python -m venv .venv
.venv/Scripts/pip install -r ai-service/requirements.txt pgserver
.venv/Scripts/python scripts/dev_db.py

# 2. Compilation des services
mvn -DskipTests package

# 3. Démarrage (services Java, IA, frontend)
bash scripts/run-local.sh
```

| URL | Description |
|---|---|
| http://localhost:3000 | Frontend |
| http://localhost:8085 | API gateway (port paramétrable : `GATEWAY_PORT=8080`) |
| http://localhost:8000/docs | Documentation OpenAPI du service IA |

Comptes de démonstration créés au premier démarrage :

| Rôle | Email | Mot de passe |
|---|---|---|
| ADMIN | admin@smartdesk.io | Admin@12345 |
| AGENT | agent@smartdesk.io | Agent@12345 |
| COLLABORATOR | sara.benali@smartdesk.io | User@12345 |

Arrêt : `bash scripts/stop-local.sh`.

> Le port 8085 est la valeur par défaut du script local pour éviter un conflit avec un
> service déjà présent sur 8080 ; Docker expose le gateway sur 8080.

---

## 5. Démarrage Docker

Deux modes, au choix.

### Option A — 100 % Docker (recommandé sur un autre PC)

Ollama, les deux modèles et l'ordre de démarrage sont gérés par Compose. L'override
`docker-compose.ollama.yml` attend la fin du téléchargement des modèles avant de lancer
le service IA : les documents de démonstration sont ainsi indexés avec les vrais
embeddings, pas avec le repli `hash:1024`.

```bash
docker compose -f docker-compose.yml -f docker-compose.ollama.yml --profile core --profile ollama up -d --build
docker compose logs -f ollama-pull   # attendre « Modèles prêts. »
docker compose ps
```

Premier démarrage : images + `qwen` (~2,3 Go) + `mxbai-embed-large` (~0,7 Go) +
`qwen2.5-coder:1.5b` (~1 Go, agent). Prévoir ~7 Go de disque libre, 8 Go de RAM minimum
(16 Go conseillés) et une connexion internet.

### Option B — Ollama déjà installé sur l'hôte

```bash
ollama pull qwen:latest
ollama pull mxbai-embed-large
ollama pull qwen2.5-coder:1.5b   # agent (function calling)
docker compose --profile core up -d --build
```

| URL | Description |
|---|---|
| http://localhost:3000 | Frontend (nginx, proxy `/api` vers le gateway) |
| http://localhost:8088 | API gateway (`GATEWAY_HOST_PORT`) |
| http://localhost:8001 | Service IA (`AI_HOST_PORT`) |
| localhost:5433 | PostgreSQL (`support` / `support_pass`, `POSTGRES_HOST_PORT`) |

> Les ports **8081 à 8084 sont internes** aux conteneurs. Les appeler directement
> renvoie 500 (en-têtes `X-User-Id` / `X-User-Role` absents) : passez toujours par
> la gateway, sur **8088**. Le port 8085 est celui du mode local, pas de Docker.
>
> `http://localhost:3000/api/...` en **502** alors que 8088 répond 200 = nginx ne
> joint plus la gateway (conteneur recréé, nouvelle adresse IP). Le `resolver`
> Docker de `docker/nginx.conf` réactualise le nom toutes les 10 s ; sur une image
> frontend antérieure, corriger avec
> `docker compose --profile core up -d --build --force-recreate frontend`.
>
> Login **403** dans le navigateur alors que `curl` répond 200 = la requête porte un
> en-tête `Origin` que la gateway refuse. Cause déjà rencontrée : un défaut écrit en
> syntaxe bash (`${VAR:-defaut}`) au lieu de Spring (`${VAR:defaut}`), qui prenait la
> valeur littérale `-http://localhost:3000`. Corrigé dans
> `services/api-gateway/src/main/resources/application.yml` (`CORS_ORIGINS`), complété
> par `proxy_set_header Host $http_host` dans `docker/nginx.conf`.

Sans override, le service IA utilise l'Ollama de l'hôte via
`DOCKER_OLLAMA_URL=http://host.docker.internal:11434` et `extra_hosts: host-gateway` : aucune
image Ollama n'est nécessaire et les modèles déjà installés sont réutilisés. Les services
`ollama` et `ollama-pull` sont derrière le profil `ollama` ; l'override force
`OLLAMA_URL=http://ollama:11434` et attend `ollama-pull` avant de démarrer l'IA.
Pour qu'un conteneur puisse joindre un Ollama hôte sous Linux, celui-ci doit écouter sur
`0.0.0.0:11434` (`OLLAMA_HOST=0.0.0.0:11434 ollama serve`). Le premier démarrage
construit les 5 jars, initialise les bases via `db/init/01-databases.sql` puis le service
`postgres-init` (idempotent, même sur un volume `pgdata` réutilisé), et indexe les
documents de démonstration.

### Ports et variante faible ressource

Le fichier `.env` (lu automatiquement par Compose) permet de déplacer les ports hôtes
sans toucher aux ports internes. Sur la machine de validation, un autre projet occupait
5432/8080 : `.env` expose donc **3000** (frontend), **8088** (gateway), **8001** (IA),
**5433** (PostgreSQL) et **11435** (Ollama).

Sur une machine à faibles ressources (RAM limitée), on peut réutiliser les jars et le
build Vite déjà produits, sans recompiler dans Docker :

```bash
mvn -DskipTests package
(cd frontend && npm run build)
docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml up -d --build
```

Cette variante construit 5 images JRE légères (~480 Mo chacune) et sert `frontend/dist`
via nginx. Les Dockerfiles multi-étapes restent la référence pour une construction
100 % reproductible.

Variables surchargeables : `JWT_SECRET`, `INTERNAL_TOKEN`, `OLLAMA_MODELS_DIR`
(permet de monter des modèles déjà téléchargés, ex. `/mnt/c/Users/<nom>/.ollama/models`
sous WSL).

---

### Basculer entre Docker et le mode local

Les deux modes utilisent les mêmes ports internes mais des ports hôtes différents :
Docker expose 3000/8088/8001/5433 (via `.env`), le mode local 3000/8085/8000.

```bash
# Arrêter le mode local puis démarrer Docker
bash scripts/stop-local.sh
docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml up -d

# Arrêter Docker puis revenir au mode local
docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml down
bash scripts/run-local.sh
```

Sous WSL, garder une session active pendant l'exécution des conteneurs
(`wsl -d Ubuntu -- sleep infinity`) : sans session, WSL peut s'arrêter et Docker
redémarre les conteneurs à chaque nouvelle commande.

## Sécurité & secrets

- **JWT** : `JWT_SECRET` (HS256) doit être identique pour `auth-service` (émission)
  et `api-gateway` (vérification). Générer un secret fort : `openssl rand -hex 32`.
  Les valeurs par défaut dans les `application.yml` sont des replis de **développement**
  clairement non-production ; en production, `JWT_SECRET` doit être fourni par
  l'environnement (`.env`, jamais commité).
- **Rotation** : changer `JWT_SECRET` (les deux services) puis les redémarrer
  invalide tous les jetons émis — les utilisateurs se reconnectent, aucune donnée
  n'est perdue. Même principe pour `INTERNAL_TOKEN` (ticket ↔ notification) et les
  mots de passe PostgreSQL (`POSTGRES_PASSWORD` + `SPRING_DATASOURCE_PASSWORD`).
- **Ne jamais committer `.env`** : il est ignoré par Git. Copier `.env.example` vers
  `.env` et y placer les secrets réels ; les commandes de génération et de rotation
  sont documentées dans `.env.example`.

## 6. API principale

Toutes les routes passent par le gateway. Sauf mention contraire, un jeton
`Authorization: Bearer <jwt>` est requis.

| Méthode | Route | Accès |
|---|---|---|
| POST | `/api/auth/register` | public |
| POST | `/api/auth/login` | public |
| GET | `/api/auth/me` | authentifié |
| GET | `/api/auth/users` | ADMIN |
| PATCH | `/api/auth/users/{id}/role` · `/active` | ADMIN |
| GET | `/api/auth/stats` | AGENT/ADMIN |
| POST | `/api/tickets` | authentifié |
| GET | `/api/tickets` | authentifié (filtré par rôle) |
| GET | `/api/tickets/{id}` · `/{id}/comments` | authentifié |
| PATCH | `/api/tickets/{id}` | AGENT/ADMIN |
| POST | `/api/tickets/{id}/comments` | authentifié |
| DELETE | `/api/tickets/{id}` | ADMIN |
| GET | `/api/tickets/stats` | AGENT/ADMIN |
| POST | `/api/kb/documents` (multipart) | AGENT/ADMIN |
| GET | `/api/kb/documents` · `/{id}` · `/{id}/download` | authentifié |
| POST | `/api/kb/documents/{id}/reindex` | AGENT/ADMIN |
| DELETE | `/api/kb/documents/{id}` | ADMIN |
| GET | `/api/kb/stats` | authentifié |
| GET | `/api/notifications` · `/unread-count` | authentifié |
| PATCH | `/api/notifications/{id}/read` · `/read-all` | authentifié |
| POST | `/api/ai/chat` | via gateway |
| POST | `/api/ai/agent/chat` | via gateway (function calling) |
| POST | `/api/ai/chat/stream` (SSE) | via gateway |
| POST | `/api/ai/search` | via gateway |
| GET | `/api/ai/health` | public (service) |
| GET | `/api/ai/conversations/{session}/messages` | via gateway |

Exemple :

```bash
TOKEN=$(curl -s -X POST http://localhost:8085/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agent@smartdesk.io","password":"Agent@12345"}' | jq -r .token)

curl -s -X POST http://localhost:8085/api/ai/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message":"Comment me connecter au VPN ?"}' | jq '.answer, .sources[0].title'
```

---

## 7. Pipeline RAG

1. **Ingestion** — le service KB envoie le fichier à `POST /api/ai/ingest` ; le service IA
   extrait le texte (PDF via pypdf, DOCX via python-docx), le découpe en fragments
   (~700 caractères, chevauchement d'une phrase), calcule les embeddings par lots et les
   stocke dans `chunks` (`vector(1024)`, index HNSW cosinus).
2. **Recherche avancée** — deux stratégies comparables :
   - `baseline` (Naive RAG) : similarité cosinus sur les `top_k` fragments ;
   - `advanced` : **réécriture de requête** (LLM few-shot + fusion d'expansions métier,
     repli heuristique), **rappel élargi** puis **rerank hybride** BM25 + similarité
     vectorielle + titre (ou rerank LLM listwise avec `RAG_RERANK_MODE=llm`).
3. **Génération** — les 5 meilleurs fragments sont injectés dans le prompt de `qwen`
   avec consigne de ne répondre qu'à partir du contexte et de citer `[S1]`… ; la réponse
   est renvoyée avec ses sources. Si Ollama est indisponible, le meilleur extrait est
   renvoyé avec un avertissement explicite.

### Évaluation (`scripts/eval_rag.py`)

Le jeu contient 7 questions faciles et 8 paraphrases difficiles, `top_k = 5`.
`--compare` mesure les deux stratégies sur exactement les mêmes questions :

| Jeu | Stratégie | hit@1 | hit@5 | MRR | précision@5 | médiane |
|---|---|---|---|---|---|---|
| Facile | baseline | 100 % | 100 % | 1,000 | 0,829 | 1,0 s |
| Facile | advanced | 100 % | 100 % | 1,000 | **0,886** | 6,5 s |
| Difficile | baseline | 38 % | 88 % | 0,625 | 0,450 | 1,1 s |
| Difficile | advanced | **88 %** | **100 %** | **0,906** | **0,625** | 6,8 s |

Δ difficile : **+50 pts de hit@1**, **+12 pts de hit@5**, **+0,281 de MRR**,
**+0,175 de précision@5**. Le coût est la réécriture LLM (~5–7 s de plus par question sur
ce CPU) ; le rerank hybride lui-même prend ~4 ms.

```bash
.venv/Scripts/python scripts/eval_rag.py --compare   # baseline vs advanced
.venv/Scripts/python scripts/eval_rag.py --chat      # + génération (lent)
```

Variables : `RAG_STRATEGY=advanced|baseline`, `RAG_QUERY_REWRITE=true|false`,
`RAG_RERANK=true|false`, `RAG_RERANK_MODE=hybrid|llm`, `REWRITE_MODEL`,
`RERANK_MODEL`, `RERANK_CANDIDATES`.

Le rapport détaillé est écrit dans `.run/rag_eval.json`.

### Évaluation DeepEval (`scripts/eval_deepeval.py`)

RAGAS n'est pas utilisé : l'évaluation de la génération repose sur **DeepEval 4.3.4**.
Deux niveaux :

- **déterministe** (toujours disponible) : `PatternMatchMetric` sur la citation
  `[S1]`/`[S2]`, la longueur minimale et le mot-clé métier attendu ; seuils 100 % de
  citations et 80 % de mots-clés ;
- **juge LLM** (optionnel) : `Faithfulness`, `AnswerRelevancy`, `ContextualRelevancy`,
  avec `--judge ollama` (modèle local) ou `--judge openai` (Groq/OpenAI).

```bash
.venv/Scripts/python.exe scripts/eval_deepeval.py --no-judge
.venv/Scripts/python.exe scripts/eval_deepeval.py --judge openai   # OPENAI_API_KEY + OPENAI_BASE_URL
```

Résultat mesuré (15 questions, stratégie advanced) : **15/15 citations, 100 % de
mots-clés, 100 % de réponses ≥ 80 caractères**, rapport dans `.run/deepeval.json`.
Le juge LLM n'a pas pu tourner sur ce poste (qwen 2,3 Go OOM avec 4 Go de RAM, aucune
clé API) : les trois métriques affichent alors `juge indisponible` sans faire échouer
les seuils déterministes.

---

## 8. Tests

### Tests automatisés Maven (JUnit 5 + MockMvc, PostgreSQL réel)

```bash
# services Java + service IA démarrés, puis :
source .run/db.env && export SMARTDESK_DB_IT=true && mvn test
```

| Suite | Contenu | Résultat |
|---|---|---|
| `JwtServiceTest` | génération/validation/expiration/altération du jeton | 4/4 |
| `AuthFlowIT` | inscription, doublon, login, mauvais mot de passe, profil | 2/2 |
| `TicketFlowIT` | création, commentaire, prise en charge, 403 agent, suppression admin | 1/1 |
| `KnowledgeBaseFlowIT` | upload + indexation persistée, stats, refus agent, suppression admin | 2/2 |
| `NotificationFlowIT` | notification interne, lecture, compteur | 2/2 |

**BUILD SUCCESS — 11 tests, 0 échec.**

### Scénario de bout en bout (via gateway, HTTP réel)

```bash
.venv/Scripts/python scripts/e2e_test.py
```

Couverture : santé du gateway, 401 sans jeton, inscription/login/mauvais mot de passe,
profil, chat RAG sourcé + historique, création de ticket + commentaire + prise en charge
+ statistiques, notifications, import et indexation d'un document, recherche vectorielle,
statistiques KB, refus de suppression pour un agent, suppression admin, liste des
utilisateurs, 403 collaborateur, santé IA.

**30 vérifications réussies.** Le scénario étendu `scripts/full_check.py` couvre en plus
le CRUD tickets complet, le téléchargement/réindexation KB, les notifications lues et
l'agent : **44/44** vérifications réussies le 23/11/2026.

### Validation Docker (WSL2)

La stack complète a été construite et exécutée dans WSL2 (Ubuntu 24.04, Docker 29.1.3,
Compose v5.6.1) avec la variante `docker-compose.prebuilt.yml` :

- 8 conteneurs démarrés (PostgreSQL, auth, tickets, KB, notifications et frontend
  **healthy**, gateway healthy, service IA fonctionnel mais healthcheck encore en
  `starting` à cause du repli Ollama) ;
- **`e2e_test.py` : 30/30** via le gateway Docker (`http://127.0.0.1:8088`) ;
- frontend nginx vérifié par `scripts/ui_check.py` : connexion, dashboard, assistant,
tickets, base de connaissances, utilisateurs — **0 erreur JavaScript, 0 requête échouée**.

> Contrainte de la machine : l'image Ollama (~1,6 Go) n'a pas pu être téléchargée dans
> l'environnement de validation (3,5 Go de RAM pour WSL, déjà occupés). Le conteneur IA a
> donc utilisé son fournisseur de repli `hash:1024` : le parcours complet (ingestion,
> recherche vectorielle pgvector, réponses sourcées) fonctionne, mais la génération LLM
> est remplacée par l'extrait le plus pertinent. Le RAG complet avec `mxbai-embed-large`
> et `qwen:latest` a été validé nativement (voir ci-dessus).

Captures : `.run/ui/01-login.png` … `06-users.png`.

### Guide de test manuel

[`TESTING.md`](TESTING.md) récapitule toutes les URLs (locales, Docker, publiques), les
comptes, les scénarios par rôle et les commandes `curl` de vérification.

### Vérifications manuelles complémentaires

- `POST /api/kb/documents` puis `GET /api/kb/stats` : `indexed = 5`,
  `totalChunks = 25` après réindexation des documents de démonstration.
- Ingestion réelle par Ollama (`mxbai-embed-large`) confirmée dans les logs du service IA.
- Génération réelle par `qwen:latest` confirmée (réponse non vide et sourcée).

---

## 9. Démo publique gratuite (sans compte)

La stack tourne en natif sur le poste (PostgreSQL, 5 services Spring Boot, FastAPI,
Ollama) et le frontend est exposé par un **Cloudflare Quick Tunnel**, sans compte ni
limite de session :

```bash
bash scripts/run-local.sh          # stack locale : 3000 / 8085 / 8000
bash scripts/tunnel-cloudflare.sh  # affiche https://<mots>.trycloudflare.com
bash scripts/serve-public.sh       # superviseur : surveillance + relance du tunnel
```

URL courante : lue avec `cat .run/tunnel.url` (actuellement
<https://bush-paradise-unlock-discipline.trycloudflare.com>). Elle ne change que si le tunnel est
recréé ; `serve-public.sh` réécrit le fichier et maintient cloudflared en vie,
`watchdog-public.sh` vérifie l'URL chaque minute et force la relance si elle ne répond
plus, et `SmartDesk-AutoStart.vbs` (dossier Démarrage de Windows) relance stack + tunnel
+ chien de garde à chaque ouverture de session.

| Compte | Email | Mot de passe |
|---|---|---|
| ADMIN | admin@smartdesk.io | Admin@12345 |
| AGENT | agent@smartdesk.io | Agent@12345 |
| COLLABORATEUR | sara.benali@smartdesk.io | User@12345 |

**Pourquoi l'ancienne URL ngrok renvoyait 404** : la page « endpoint offline » signifie
que le processus ngrok n'était plus lancé. En offre gratuite, ngrok attribue une URL
aléatoire à chaque démarrage ; l'ancien lien ne peut pas être réutilisé.

**24 h/24 gratuitement** : cloudflared + `serve-public.sh` n'expirent pas, mais la
machine doit rester allumée et le tunnel lancé (sinon 404/502). Pour une URL fixe avec
ngrok, utiliser le domaine statique **attribué** (section 11.3) et `serve-ngrok.sh`. Cloudflare ne garantit
pas la disponibilité d'un **Quick Tunnel** : chaque redémarrage du processus crée une
nouvelle URL. Pour un lien fixe, utiliser un tunnel nommé ou un domaine statique ngrok. Pour survivre à un
redémarrage, ajouter `bash scripts/serve-public.sh` au démarrage de Windows
(Planificateur de tâches → « Au démarrage ») ; pour ne plus dépendre du poste, héberger
la stack sur une VM Oracle Cloud Always Free (section 11.5). Un lien **stable** exige un
domaine Cloudflare (tunnel nommé, section 11.4).

Guide de test complet (toutes les URLs locales/Docker/publiques, comptes, scénarios par
rôle, exemples `curl`, dépannage) : [`TESTING.md`](TESTING.md).

---

## 10. Limites connues

- **Docker validé sous WSL2** : les 8 conteneurs applicatifs ont été construits, lancés
  et testés (E2E 30/30, UI 0 erreur). En revanche, l'image Ollama n'a pas pu être
  téléchargée sur cette machine (RAM/stockage insuffisants), donc la validation Docker a
  utilisé le repli d'embeddings `hash:1024` ; le RAG complet avec Ollama a été validé
  nativement.
- **Ressources** : 7,4 Go de RAM et 12 Go de disque libres sur le poste de validation,
  dont 3,5 Go pour WSL. La session WSL doit rester active pendant l'exécution des
  conteneurs (`wsl -d Ubuntu -- sleep infinity`) ; sans session, WSL peut s'arrêter et
  Docker redémarre les conteneurs à chaque appel.
- **Performances CPU** : la génération LLM prend ~50–60 s par réponse et la recherche
  ~3 s (embedding de la question). Sur GPU, ces temps sont nettement réduits.
- Le rerank par défaut est hybride (BM25 + vecteur + titre), sans cross-encoder : il est
  rapide et déterministe, mais la précision@5 reste limitée par les fragments voisins
  d'un même document (0,625 sur les paraphrases difficiles).
- La réécriture LLM ajoute ~5–7 s par recherche sur ce CPU ; `RAG_STRATEGY=baseline`
  conserve le mode Naive RAG pour les environnements contraints.
- **Démo publique** : tunnel Pinggy gratuit, avertissement à accepter une fois, expiration
  après 60 min et URL différente à chaque redémarrage. Le frontend est servi par le serveur
  de développement Vite (démo), pas par un serveur de production.
- L'isolation des services repose sur le réseau Docker et les en-têtes internes ; en
  production il faudrait un mTLS ou une authentification de service.
- `JWT_SECRET`, `INTERNAL_TOKEN` et les mots de passe PostgreSQL sont des valeurs de
  développement à remplacer par des secrets d'environnement.
- Le port 8085 du mode local est propre à cette machine (8080 déjà occupé) ; Docker
  utilise bien 8080.
- **Ollama sous Windows** : utiliser `OLLAMA_URL=http://localhost:11434` et non
  `127.0.0.1`, car le port `127.0.0.1:11434` peut être capté par le relais WSL, dont les
  modèles diffèrent. Dans ce cas le service IA bascule sur l'embedding `hash:1024`, ne
  retrouve plus les chunks indexés avec `mxbai-embed-large` et renvoie des réponses sans
  source. Depuis cette version, le service détecte ce changement de fournisseur au premier appel et recalcule automatiquement les embeddings des chunks avec le fournisseur actif (`reindex_embeddings` dans `rag.py`) : le message « je n'ai pas trouvé d'information » n'est plus systématique, la qualité de récupération restant celle du repli lexical. Avec un Docker Engine exécuté **dans WSL2**, `host.docker.internal` peut pointer
vers `172.17.0.1` et refuser la connexion : utiliser l'IP de l'hôte Windows
(`ip route | awk '/default/ {print $3}'`) dans `OLLAMA_URL`, ou lancer Ollama dans le
même réseau Docker (`--profile ollama`).

Sur le poste de validation (26/11/2026), `127.0.0.1:11434` et `localhost:11434` exposent
deux magasins différents : `127.0.0.1` sert les modèles du démon Windows, `localhost`
ceux du relais WSL (`qwen:latest`, `mxbai-embed-large`, `qwen2.5-coder:1.5b`). Toujours
vérifier avec `curl -s http://localhost:11434/api/tags`.

---

## 11. URL stable gratuite & clés API gratuites

### 11.1 Pinggy expire : oui

Le plan gratuit Pinggy est un outil de **partage temporaire** : session coupée au bout de
60 minutes, URL différente à chaque lancement et page intercalaire « Enter site ». Aucun
réglage côté projet ne rend cette URL persistante — c'est une limite du fournisseur.
Deux réponses possibles :

- **rester en ligne sans intervention** : `bash scripts/tunnel-watch.sh` (superviseur
  fourni) relance une session dès l'expiration et met à jour `.run/tunnel.url` ;
- **obtenir une URL stable** : utiliser l'une des solutions ci-dessous.

### 11.2 Comparatif des solutions gratuites

| Solution | URL stable | Compte | Remarques |
|---|---|---|---|
| **ngrok** (déjà installé ici) | oui, **1 domaine statique gratuit** par compte | oui | pas de coupure à 60 min ; quota mensuel et page d'avertissement sur le plan gratuit |
| **Cloudflare Tunnel** (nommé) | oui | oui + un domaine | le plus « production » ; le tunnel rapide (`trycloudflare.com`) donne une URL aléatoire à chaque démarrage |
| **Cloudflare Tunnel** (rapide) | non | non | aucun compte, URL aléatoire, aucune garantie de disponibilité |
| **Tailscale Funnel** | oui (`machine.tailnet.ts.net`) | oui | gratuit, HTTPS public sur 443/8443/10000 |
| **zrok** (share réservé) | oui | oui | quota gratuit, réservation d'un nom |
| **Oracle Cloud Always Free** | oui (IP publique) | oui (carte pour vérification, non débitée) | la stack **complète** tourne en permanence : 4 vCPU ARM + 24 Go de RAM |
| Serveur personnel + IP publique | oui | FAI | NAT/ports à ouvrir, pas toujours possible |

> Les quotas des offres gratuites évoluent : vérifier la page « pricing » du fournisseur
> avant une soutenance. Une URL stable **sans domaine payant** est possible avec ngrok
> (domaine statique gratuit), Tailscale Funnel, zrok ou une VM Oracle Always Free.

### 11.3 ngrok — URL stable avec le domaine gratuit attribué

ngrok est installé (`.run/bin/ngrok.exe`). En offre gratuite, ngrok attribue **un seul
domaine statique**, avec un nom aléatoire du type `abc-12-34-56-78.ngrok-free.app`.
Il ne permet **pas** de choisir un sous-domaine personnalisé : utiliser
`mon-assistant.ngrok-free.app` renvoie `ERR_NGROK_313` (« Only paid plans may create
endpoints with custom subdomains »).

1. Ouvrir <https://dashboard.ngrok.com/domains> et copier le domaine affiché.
2. Lancer le tunnel avec **ce domaine exact** :

```bash
# Une fois : URL écrite dans .run/tunnel.url
NGROK_DOMAIN=<domaine-copié>.ngrok-free.app bash scripts/tunnel-ngrok.sh

# Superviseur : relance ngrok avec le même domaine après un arrêt
NGROK_DOMAIN=<domaine-copié>.ngrok-free.app bash scripts/serve-ngrok.sh
```

Sans domaine, `bash scripts/tunnel-ngrok.sh` fonctionne mais donne une URL aléatoire à
chaque démarrage. Le domaine statique gratuit reste soumis aux quotas ngrok et à la
machine allumée : ce n'est pas une garantie de disponibilité à 100 %. Pour un lien
réellement permanent sans dépendre du poste, utiliser une VM Oracle Always Free
(section 11.5).

### 11.4 Cloudflare Tunnel

```bash
# 1. Binaire (téléchargement direct, sans GitHub)
curl -L -o cloudflared.exe https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
# 2. Tunnel nommé : nécessite un domaine dans Cloudflare
cloudflared tunnel login
cloudflared tunnel create smartdesk
cloudflared tunnel route dns smartdesk smartdesk.mondomaine.fr
cloudflared tunnel run --url http://localhost:3000 smartdesk
```

Le tunnel nommé survit aux redémarrages et ne dépend pas de la machine allumée côté
service : seule la machine locale doit rester allumée. Sans domaine, `cloudflared tunnel
--url http://localhost:3000` fonctionne immédiatement mais avec une URL aléatoire
`*.trycloudflare.com`.

### 11.5 Hébergement permanent de toute la stack : Oracle Cloud Always Free

C'est la seule option **100 % gratuite et permanente** pour les 5 services Java, l'IA et
PostgreSQL : une VM ARM « Always Free » (4 cœurs, 24 Go de RAM, 200 Go de disque).

1. Créer une instance Ubuntu 24.04 ARM (Always Free) et ouvrir les ports 3000 et 8080
   dans la Security List + `ufw`.
2. Installer Docker et Compose, puis cloner le dépôt.
3. `docker compose -f docker-compose.yml -f docker-compose.ollama.yml --profile core --profile ollama up -d --build`
   (24 Go de RAM suffisent largement, Ollama inclus).
4. L'URL publique est `http://<ip-publique>:3000` ; ajouter un nom de domaine et
   Cloudflare/Nginx pour le HTTPS.

### 11.6 Clés API IA gratuites — déjà branchées

Le service IA accepte un endpoint **compatible OpenAI** en plus d'Ollama
(`ai-service/app/llm.py`). Aucune clé n'est nécessaire : sans clé, tout passe par Ollama.
Si une clé est fournie, l'API passe devant, avec **repli automatique sur Ollama** en cas
d'erreur ou de quota atteint.

| Fournisseur | `LLM_API_BASE` | `LLM_API_MODEL` | Gratuité |
|---|---|---|---|
| **DeepInfra** (défaut) | `https://api.deepinfra.com/v1/openai` | `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo` | paiement à l'usage ; **solde requis** pour inférer |
| **Groq** (le plus rapide) | `https://api.groq.com/openai/v1` | `llama-3.1-8b-instant` | offre gratuite généreuse, pas de carte |
| **OpenRouter** | `https://openrouter.ai/api/v1` | `meta-llama/llama-3.1-8b-instruct:free` | modèles suffixés `:free` |
| **Mistral** | `https://api.mistral.ai/v1` | `mistral-small-latest` | niveau gratuit « Experiment » |
| **Google Gemini** | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.0-flash` | niveau gratuit avec quotas |

Configuration (mode Docker : dans `.env` à la racine ; mode natif : `scripts/run-local.sh`
charge automatiquement les variables `LLM_*` depuis `.env`) :

```bash
LLM_PROVIDER=auto
LLM_API_BASE=https://api.deepinfra.com/v1/openai
LLM_API_MODEL=meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo
LLM_API_KEY=<votre-clé>       # uniquement dans .env, jamais dans le dépôt
```

> **Clé DeepInfra du 26/11/2026** : authentification valide (`GET /models` → 200,
> 180 modèles), mais inférence refusée en **HTTP 402** (« You need positive balance »).
> Le code bascule alors sur Ollama ; il suffit de créditer le compte DeepInfra pour que
> `LLM_API_MODEL` soit réellement utilisé. `GET /api/ai/health` indique le fournisseur
> **joignable**, pas le droit d'inférer : un solde nul n'y apparaît pas.

`GET /api/ai/health` indique le fournisseur actif (`llm_provider`) : `api:llama-3.1-8b-instant`
ou `ollama:qwen:latest`. Effet attendu : génération en ~1 s au lieu de 30–60 s sur CPU.
Les **embeddings restent locaux** (`mxbai-embed-large`) pour ne pas invalider les
vecteurs déjà indexés : changer de modèle d'embedding impose une réindexation complète.

### 11.7 Autres clés gratuites utiles (non branchées)

| Besoin | Service | Offre gratuite |
|---|---|---|
| E-mail transactionnel (notifications) | Resend | 3 000 e-mails/mois |
| Suivi d'erreurs front/back | Sentry | 5 000 événements/mois |
| PostgreSQL managé | Neon / Supabase | base gratuite avec quota |
| Stockage de documents | Cloudflare R2 | 10 Go + pas d'egress |
| Recherche web pour l'assistant | Tavily / Brave Search API | crédits mensuels gratuits |

Ces ajouts restent hors du périmètre actuel et s'intègrent sans changer l'architecture.

---

## 12. Observabilité, résilience, cache et streaming

Toutes ces briques sont **optionnelles** : sans elles, la plateforme démarre à
l'identique.

### 12.1 Métriques Prometheus (activées par défaut)

Chaque service expose `/actuator/prometheus` (HTTP, JVM, Hikari, resiliences).

```bash
for p in 8081 8082 8083 8084 8085; do
  curl -s http://127.0.0.1:$p/actuator/metrics | head -c 0
  curl -s http://127.0.0.1:$p/actuator/prometheus | grep -c '^http_server_requests'
done
```

Pile complète (Zipkin + Prometheus + Grafana), à réserver à une machine ≥ 8 Go :

```bash
# TRACING_ENABLED=true active l'envoi des traces vers Zipkin.
TRACING_ENABLED=true docker compose --profile core --profile observability up -d
# Zipkin    http://localhost:9411
# Prometheus http://localhost:9090  (cibles : 5 services)
# Grafana   http://localhost:3001   (admin / admin, dashboard « SmartDesk »)
```

Sans `TRACING_ENABLED=true`, le tracing est coupé dans Docker : les traces ne
partent pas et les logs ne contiennent plus de `UnknownHostException: zipkin`
(le conteneur Zipkin n'existe que dans le profil `observability`).

En mode natif, les services envoient déjà leurs traces à `ZIPKIN_URL`
(`http://localhost:9411/api/v2/spans` par défaut). Le dashboard provisionné affiche
débit HTTP, latence p95, heap JVM et circuits ouverts.

### 12.2 Traces distribuées

Gateway et services partagent le même `traceId` (Micrometer + Brave + Zipkin).
Vérification :

```bash
curl -s http://localhost:9411/api/v2/services
curl -s 'http://localhost:9411/api/v2/traces?serviceName=ticket-service&limit=1'
```

### 12.3 Résilience des appels sortants

`ticket-service` protège ses appels à l'IA et aux notifications :
`@Retry` + `@CircuitBreaker` (seuil 50 %, fenêtre 10, ouverture 15 s), avec repli
non bloquant. Si l'IA tombe, les tickets sont **toujours créés** ; le circuit s'ouvre
après 5 échecs et les appels suivants sont court-circuités.

```bash
# IA arrêtée : observer l'état du disjoncteur
curl -s http://127.0.0.1:8082/actuator/prometheus | grep 'name="aiService"' | grep state
```

L'indicateur de santé du disjoncteur est volontairement désactivé : une dépendance
optionnelle en panne ne doit pas rendre `ticket-service` « DOWN ».

### 12.4 Cache Redis

Le service base de connaissances met en cache la liste des documents et les
statistiques (TTL 60 s), avec invalidation à l'import, la réindexation et la
suppression.

```bash
# Par défaut : cache mémoire, aucune dépendance
bash scripts/run-local.sh

# Avec Redis (docker compose --profile cache up -d)
CACHE_TYPE=redis REDIS_HOST=localhost bash scripts/run-local.sh

# Vérifier les clés
docker exec <redis> redis-cli --scan
```

### 12.5 Streaming de l'assistant

```bash
curl -N -X POST http://localhost:8000/api/ai/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment se connecter au VPN ?"}'
# event: meta   → sources et session
# event: token  → fragments de réponse
# event: done   → réponse complète, latence, used_llm
```

Le frontend consomme ce flux (`ReadableStream`) et affiche la réponse au fil de l'eau ;
`POST /api/ai/chat` reste disponible pour les clients non-streaming.

### 12.6 CI, SBOM et vulnérabilités

Deux workflows seulement, et ils ont des rôles complémentaires :

| Workflow | Déclencheur | Ce qu'il produit |
|---|---|---|
| `.github/workflows/ci.yml` | `push` sur `main`/`master` et `pull_request` | verdict qualité/sécurité, SBOM en artefacts — **aucune image** |
| `.github/workflows/images.yml` | `push` sur `main` + `workflow_dispatch` | images Docker poussées dans **GitHub Packages (GHCR)** |

#### 12.6.1 `ci.yml` — un job par brique, aucun déploiement

| Job (nom affiché) | Rôle | Sortie |
|---|---|---|
| `backend` — Backend (Spring Boot) | `mvn -B verify` sur le reactor multi-modules : compilation, tests JUnit 5 + MockMvc (PostgreSQL réel), packaging des jars | artefact `sbom-maven` (`target/bom.json`, CycloneDX) |
| `ai-service` — Service IA (FastAPI) | installation des dépendances, `compileall` (syntaxe), `pip-audit --strict` (CVE Python) | — |
| `frontend` — Frontend (React/Vite) | `npm ci`, `npm audit --omit=dev`, `npm run build`, `npm sbom` | artefact `sbom-frontend` |
| `security` — Scan de vulnérabilités (Trivy) | scan du système de fichiers + secrets (CRITICAL/HIGH, `ignore-unfixed`), export SARIF | onglet **Security → Code scanning** |
| `manifests` — Manifestes Kubernetes et ArgoCD | `kubeconform -strict` sur `deploy/` puis validation du rendu `kubectl kustomize deploy/k8s` | — |

Les jobs sont indépendants : un échec sur le frontend n'empêche pas le backend de
tourner, ce qui donne le verdict complet en un seul passage. Les SBOM servent à
tracer les dépendances (fournisseur, version, licence) ; Trivy couvre les CVE
applicatives, `npm audit` / `pip-audit` couvrent les écosystèmes Node et Python.

#### 12.6.2 `images.yml` — qui publie quoi dans GitHub Packages

`permissions` : `contents: read` + `packages: write`. L'image est toujours nommée
`ghcr.io/${{ github.repository }}/<service>`, soit **`ghcr.io/ahmedsb22/digital/<service>`**,
avec deux tags : `1.0.0` (mutable, réécrit à chaque push sur `main`, utilisé par
`deploy/k8s/*.yaml`) et `${{ github.sha }}` (immuable, pour la traçabilité et les retours arrière).

| Job | Package publié | Rôle du service dans la stack |
|---|---|---|
| `java` (matrice ×5) | `api-gateway` | point d'entrée unique (Spring Cloud Gateway), routage vers les services, validation du JWT |
| `java` | `auth-service` | comptes, émission des JWT, rôles (`COLLABORATOR`/`AGENT`/`ADMIN`) |
| `java` | `ticket-service` | cycle de vie des tickets (CRUD, statuts, affectation) |
| `java` | `knowledge-base-service` | articles de la base de connaissances + embeddings pgvector pour le RAG |
| `java` | `notification-service` | consommation Kafka, notifications issues des événements tickets |
| `frontend` | `frontend` | build Vite servi par nginx, proxy `/api` vers la gateway |
| `ai` | `ai-service` | FastAPI : récupération pgvector, appel LLM, streaming SSE, évaluation |

Chaque job Java exécute `mvn -pl services/<service> -am -DskipTests package` (l'image
réutilise le jar construit), puis `docker/build-push-action` avec
`docker/java-runtime.Dockerfile` (`JAR_FILE` en build-arg). Frontend et IA utilisent
respectivement `docker/frontend.Dockerfile` et `docker/ai-service.Dockerfile`.
Les tests ne sont pas rejoués ici : c'est le rôle de `ci.yml`, ce qui évite de payer
deux fois la même suite sur le même commit.

C'est pourquoi la colonne **Packages** apparaît à droite de la page du dépôt : ce sont
les images conteneur rattachées au dépôt, publiques comme lui, consommées par
Kubernetes/ArgoCD. Un package se supprime depuis sa page (`Package settings → Delete
package`) ou via l'API `DELETE /user/packages/container/<nom>` ; supprimer le package
casse le déploiement qui référence encore `:1.0.0`.

- SBOM local : `mvn org.cyclonedx:cyclonedx-maven-plugin:2.9.1:makeAggregateBom`
  → `target/bom.json` (CycloneDX 1.6).
- Audits locaux : `npm audit --omit=dev` (0 vulnérabilité),
  `.venv/Scripts/python.exe -m pip_audit -r ai-service/requirements.txt`.

Le détail des statuts, mesures et limites est dans [AUDIT.md](AUDIT.md).

## 13. Groq, pièces jointes, e-mail et RGPD (26/11/2026)

- Fournisseur LLM prioritaire : **Groq** (`openai/gpt-oss-120b`), configuré par
  `GROQ_API_KEY`, `GROQ_API_BASE` et `GROQ_MODEL` ; repli DeepInfra puis Ollama.
- Pièces jointes : `POST /api/tickets/{id}/attachments` (multipart `file`),
  `GET .../attachments`, `GET .../attachments/{attachmentId}`,
  `DELETE .../attachments/{attachmentId}`. 10 Mo maximum, types contrôlés,
  accès limité au propriétaire et au support. En Docker, volume `attachments-data`.
- Reset par e-mail : renseigner `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`,
  `MAIL_PASSWORD`, `MAIL_FROM` et `PASSWORD_RESET_URL_BASE`. Sans `MAIL_HOST`,
  le jeton est créé mais aucun e-mail n'est envoyé.
- Page publique : `http://localhost:3000/#/reset?token=...`.
- RGPD : `python scripts/rgpd_purge.py` (simulation) puis `--apply`.
- Accessibilité : lien d'évitement, `lang="fr"`, libellés ARIA sur les actions.

## 14. Utiliser l'Ollama de l'hôte sans l'image Docker de 3,4 Go

L'image `ollama/ollama:latest` (~3,4 Go) et le modèle `qwen:latest` (~4 Go) ne sont
**pas nécessaires** : l'Ollama installé sur l'hôte expose déjà `mxbai-embed-large`
(embeddings) et `qwen2.5-coder:1.5b`. La génération peut passer par Groq.

```bash
# 1. Ne PAS utiliser le profil ollama ni docker-compose.ollama.yml
# 2. Dans .env :
#    OLLAMA_URL=http://localhost:11434                 (mode local)
#    DOCKER_OLLAMA_URL=http://host.docker.internal:11434 (conteneurs)
#    LLM_MODEL=qwen2.5-coder:1.5b
#    GROQ_API_KEY=...                                  (génération)
# 3. Démarrer uniquement le cœur :
docker compose --profile core up -d --build
```

Vérifications :

```bash
docker compose exec ai-assistant-service \
  python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags').status)"
curl -s http://localhost:8001/api/ai/health
# embedding_provider doit être ollama:mxbai-embed-large, pas hash:1024
```

Pour récupérer l'espace :

```bash
docker image rm -f ollama/ollama:latest
docker builder prune -af
docker image prune -af
```

Le profil `observability` ajoute ~500 Mo (Prometheus, Grafana, Zipkin) : ne l'activer
que si nécessaire. La variante `docker-compose.prebuilt.yml` évite les images de build
Maven et réduit fortement l'espace utilisé.

## 15. Build Docker prudent (WSL qui se ferme)

Un `docker compose ... up -d --build` lance les builds en parallèle et peut tuer
WSL par épuisement de RAM/disque (5 images Java + IA + Kafka + PostgreSQL).

```bash
# 1. Arrêter la stack locale native pour libérer la RAM
bash scripts/stop-local.sh

# 2. Libérer le disque (minimum ~8 Go libres)
docker builder prune -af
docker image prune -af
docker system df

# 3. Construire un service à la fois, avec les jars déjà compilés
bash scripts/docker-build-safe.sh
```

Le script vérifie l'espace libre, impose `COMPOSE_PARALLEL_LIMIT=1`, réutilise
`docker-compose.prebuilt.yml` et construit les services séquentiellement.

## ML (honnête) & démonstration
- Classifieur : TF-IDF + LogisticRegression **calibré** + **abstention** (sous seuil -> `OTHER`).
- Évaluation **honnête** : F1 synthétique (borne haute) VS F1 **réel** (jeu écrit à la main `eval_manual.csv`), écart documenté.
- Rapports : `docs/models/classification_report.md`, `docs/models/model_card.md`.
- CI : job **ml-eval** (F1 réel bloquant, seuil 0.65) + **rag-eval** bloquant + DeepEval.
- Démo : voir `DEMO.md`.
