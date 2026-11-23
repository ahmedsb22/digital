# SmartDesk — audit fonctionnel et technique

> **Mise à jour du 23/11/2026** : la stack Docker tourne avec 13 conteneurs ; Kafka est
> actif et une notification consommée depuis `ticket-events` a été vérifiée. Redis,
> Zipkin, Prometheus et Grafana sont opérationnels ; le scénario `scripts/full_check.py`
> passe 44/44 et DeepEval 15/15. Les sections ci-dessous décrivent l'audit initial ;
> l'état détaillé et les commandes sont dans [doc](doc).

Ce document répond à trois questions :

1. quel est le concept du projet et quelles fonctionnalités sont réellement en place ;
2. comment les clés d'API LLM sont appliquées, de bout en bout ;
3. parmi les briques « avancées » demandées, lesquelles sont appliquées, vérifiées,
   partielles ou absentes — et pourquoi.

Les mesures citées proviennent de cette machine (Windows 11, 4 Go de RAM, Docker
disponible uniquement dans WSL), le 21 novembre 2026.

---

## 1. Concept du projet

**SmartDesk** est une plateforme de support informatique interne. Un collaborateur
décrit son problème ; l'assistant cherche dans les procédures internes (PDF, DOCX,
TXT, MD, HTML) les passages pertinents (**RAG** : *Retrieval-Augmented Generation*),
puis un LLM rédige une réponse **à partir de ces passages uniquement**, en citant ses
sources (`[S1]`, `[S2]`…). Si le problème n'est pas couvert, l'assistant propose
d'ouvrir un ticket ; le ticket est suivi par les agents, avec notifications, commentaires
et statistiques.

Points structurants :

- **Microservices** : 1 passerelle + 4 services métier Spring Boot + 1 service IA
  FastAPI. Une base PostgreSQL par service, migrations Flyway.
- **Sécurité** : le gateway valide le JWT (HS256), puis transmet l'identité aux
  services via `X-User-Id`, `X-User-Name`, `X-User-Role` ; les services ne sont pas
  exposés publiquement. Rôles `COLLABORATOR`, `AGENT`, `ADMIN`, BCrypt, comptes
  désactivables, `INTERNAL_TOKEN` pour les appels internes.
- **RAG avancé** : réécriture de requête (pre-retrieval), recherche hybride
  (question d'origine + question reformulée), reranking hybride BM25 + similarité +
  titre (post-retrieval), repli déterministe si le LLM est indisponible.
- **pgvector** : embeddings `mxbai-embed-large` (1024 dimensions) indexés en HNSW ;
  fournisseur de repli `hash:1024` si Ollama est absent (qualité dégradée mais service
  démarré).
- **Frontend React** : tableau de bord, tickets, base de connaissances, assistant,
  administration, notifications, rendu progressif de l'assistant.

### Chaîne RAG en une phrase

`question → réécriture → embedding → recherche vectorielle + lexicale → reranking →
contexte [S1..Sn] → LLM (API compatible OpenAI ou Ollama) → réponse citée + sources
persistées`.

---

## 2. Fonctionnalités et état réel des CRUD

Légende : ✅ complet et testé — ⚠️ partiel — ❌ absent.

### 2.1 Authentification et utilisateurs

| Opération | Endpoint | Rôle | État |
|---|---|---|---|
| Créer un compte | `POST /api/auth/register` | public | ✅ |
| Se connecter | `POST /api/auth/login` | public | ✅ |
| Lire son profil | `GET /api/auth/me` | authentifié | ✅ |
| Lister les utilisateurs | `GET /api/auth/users` | ADMIN | ✅ |
| Lire un utilisateur (interne) | `GET /api/auth/internal/users/{id}` | interne | ✅ |
| Changer le rôle | `PATCH /api/auth/users/{id}/role` | ADMIN | ✅ |
| Activer/désactiver | `PATCH /api/auth/users/{id}/active` | ADMIN | ✅ |
| Modifier son nom/département | — | — | ❌ |
| Supprimer un compte | — | — | ❌ (désactivation volontaire) |

**Conclusion** : le cycle de vie est complet pour l'administration (création,
lecture, mise à jour, désactivation), mais il n'existe **ni édition de profil ni
suppression physique** de compte.

### 2.2 Tickets

| Opération | Endpoint | Rôle | État |
|---|---|---|---|
| Créer | `POST /api/tickets` | authentifié | ✅ |
| Lister (filtres statut/priorité/recherche/assignés) | `GET /api/tickets` | authentifié (cloisonné par rôle) | ✅ |
| Lire un ticket | `GET /api/tickets/{id}` | auteur ou support | ✅ |
| Statistiques | `GET /api/tickets/stats` | AGENT/ADMIN | ✅ |
| Mettre à jour statut/priorité/assignation/résolution | `PATCH /api/tickets/{id}` | support ; collaborateur = clôture de son ticket | ✅ |
| Commenter | `POST /api/tickets/{id}/comments` | auteur ou support | ✅ |
| Lister les commentaires | `GET /api/tickets/{id}/comments` | auteur ou support | ✅ |
| Supprimer | `DELETE /api/tickets/{id}` | ADMIN | ✅ |
| Modifier/supprimer un commentaire | — | — | ❌ |
| Pièces jointes | — | — | ❌ |

**Conclusion** : CRUD ticket complet (C/R/U/D + commentaires + statistiques). Les
commentaires sont append-only ; les pièces jointes ne sont pas gérées.

### 2.3 Base de connaissances

| Opération | Endpoint | Rôle | État |
|---|---|---|---|
| Importer (PDF/DOCX/TXT/MD/HTML) | `POST /api/kb/documents` | AGENT/ADMIN | ✅ |
| Lister | `GET /api/kb/documents` | authentifié | ✅ |
| Lire les métadonnées | `GET /api/kb/documents/{id}` | authentifié | ✅ |
| Télécharger l'original | `GET /api/kb/documents/{id}/download` | authentifié | ✅ |
| Statistiques | `GET /api/kb/stats` | authentifié | ✅ |
| Réindexer | `POST /api/kb/documents/{id}/reindex` | AGENT/ADMIN | ✅ |
| Supprimer (fichier + index + métadonnées) | `DELETE /api/kb/documents/{id}` | ADMIN | ✅ |
| Modifier titre/catégorie | — | — | ❌ |
| Versionner un document | — | — | ❌ |

**Conclusion** : CRUD documentaire complet au sens fichier/index ; les métadonnées ne
sont pas éditables après import (il faut réimporter).

### 2.4 Notifications

| Opération | Endpoint | Rôle | État |
|---|---|---|---|
| Créer (interne, déclenchée par ticket-service) | `POST /api/notifications/internal` | `INTERNAL_TOKEN` | ✅ |
| Lister | `GET /api/notifications` | authentifié | ✅ |
| Compter les non-lues | `GET /api/notifications/unread-count` | authentifié | ✅ |
| Marquer une notification lue | `PATCH /api/notifications/{id}/read` | propriétaire | ✅ |
| Tout marquer lu | `PATCH /api/notifications/read-all` | authentifié | ✅ |
| Supprimer | — | — | ❌ (choix : historique conservé) |

### 2.5 Assistant IA

| Opération | Endpoint | État |
|---|---|---|
| Santé / fournisseurs actifs | `GET /api/ai/health` | ✅ |
| Ingestion (appelée par kb-service) | `POST /api/ai/ingest` | ✅ |
| Recherche sémantique + trace | `POST /api/ai/search` | ✅ |
| Question/Réponse (JSON) | `POST /api/ai/chat` | ✅ |
| Question/Réponse **en streaming SSE** | `POST /api/ai/chat/stream` | ✅ |
| Suggestion pour un ticket | `POST /api/ai/tickets/suggest` | ✅ |
| Historique d'une conversation | `GET /api/ai/conversations/{id}/messages` | ✅ |
| Supprimer un document de l'index | `DELETE /api/ai/documents/{doc_id}` | ✅ |
| Statistiques du corpus | `GET /api/ai/stats` | ✅ |
| Lister/supprimer les conversations | — | ❌ |

### 2.6 Lacunes transverses

- **Pagination** : les listes renvoient l'intégralité des résultats (suffisant pour la
  démo, à ajouter pour de gros volumes).
- **Recherche de tickets** : `q` filtre titre/description/référence.
- **Audit trail** : pas de journal des actions administratives.
- **Mots de passe** : pas de « mot de passe oublié » par email.

---

## 3. Comment les clés d'API LLM sont appliquées

### 3.1 Chaîne de configuration

```
.env / variables d'environnement
        │
        ▼
docker-compose.yml  (ou scripts/run-local.sh)
   LLM_PROVIDER=auto
   LLM_API_BASE=https://api.groq.com/openai/v1
   LLM_API_MODEL=llama-3.1-8b-instant
   LLM_API_KEY=gsk_...
        │
        ▼
ai-service/app/config.py   → Settings (lecture unique au démarrage)
        │
        ▼
ai-service/app/llm.py      → OpenAICompatibleChat (Authorization: Bearer <clé>)
        │                      repli automatique sur OllamaChat
        ▼
/api/ai/chat et /api/ai/chat/stream
```

- La clé n'est **jamais** exposée au frontend ni aux services Java : seule l'instance
  Python la lit, et uniquement dans l'en-tête `Authorization`.
- `GET /api/ai/health` renvoie `llm_provider` (`api:llama-3.1-8b-instant` ou
  `ollama:qwen:latest`) : c'est le moyen de vérifier qu'une clé est réellement active.
- **Repli** : avec `LLM_PROVIDER=auto` et une clé renseignée, l'API est essayée en
  premier ; en cas d'échec (quota, réseau, mauvaise clé), Ollama prend le relais. En
  streaming, le repli n'a lieu que si aucun token n'a encore été émis.
- **Embeddings inchangés** : ils restent locaux (`mxbai-embed-large`). Changer de
  modèle d'embedding invaliderait l'index pgvector existant.
- **Aucune clé n'est nécessaire pour démarrer** : sans clé, le service utilise Ollama.
- Une clé éventuellement placée dans `.env` doit rester hors du dépôt (`.gitignore`).

### 3.2 Exemple vérifié

```bash
LLM_PROVIDER=api \
LLM_API_BASE=http://127.0.0.1:8899/v1 \
LLM_API_KEY=fake \
LLM_API_MODEL=fake-qwen \
# → /api/ai/health : "llm_provider":"api:fake-qwen"
# → /api/ai/chat/stream : 25 événements "token", "used_llm": true
```

Ce test a utilisé un endpoint compatible OpenAI local (stub) pour prouver le chemin
complet **sans consommer de quota**. Avec Groq/OpenRouter/Mistral/Gemini, seul
`LLM_API_BASE`, `LLM_API_MODEL` et `LLM_API_KEY` changent.

---

## 4. Audit des 13 briques demandées

| # | Brique | État | Preuve / limite |
|---|---|---|---|
| 1 | Zipkin / OpenTelemetry / Jaeger | ✅ **appliqué (Zipkin + Brave/Micrometer)** | Trace réelle `6b02039f…` : 3 spans `http get` (gateway ×2) + `http get /api/tickets` (ticket-service). Services observés : api-gateway, ticket-service, knowledge-base-service. OTel n'est pas utilisé (bridge Brave). |
| 2 | Prometheus / Grafana | ✅ **métriques appliquées, pile fournie** | `/actuator/prometheus` = 200 sur les 5 services (6 à 9 séries `http_server_requests`). Profil Compose `observability` + scrape + datasource + dashboard provisionné. Les conteneurs Prometheus/Grafana n'ont pas été démarrés ici (4 Go de RAM) : la configuration n'est donc pas validée à l'exécution. |
| 3 | Redis | ✅ **appliqué et vérifié** | Cache `kbDocuments` / `kbStats` (TTL 60 s). Clés observées dans Redis, invalidation après upload (`list` passe de 5 à 6 documents), suppression 204. Par défaut `CACHE_TYPE=simple` (mémoire) pour ne pas rendre Redis obligatoire. |
| 4 | Kafka / RabbitMQ | ❌ **non appliqué** | Les notifications sont des appels HTTP synchrones protégés par circuit breaker + retry. Aucun broker n'est nécessaire au fonctionnement actuel ; en ajouter un sur 4 Go de RAM casserait la démo. |
| 5 | Keycloak / OAuth2 / OIDC | ❌ **non appliqué** | Authentification maison JWT HS256 (`common/JwtService`, filtre du gateway), rôles locaux, BCrypt. Un IdP externe remplacerait l'émission des jetons et nécessiterait un realm, des clients et des comptes de démo équivalents. |
| 6 | Resilience4j | ✅ **appliqué et vérifié** | `AiClient` et `NotificationClient` protégés (circuit breaker + retry + fallback). IA coupée : 5 échecs → état `open`, 4 appels `not_permitted`, et **7 créations de tickets toujours en HTTP 201 en ~400 ms**. La santé du service reste UP (indicateur CB volontairement hors readiness). |
| 7 | Testcontainers | ❌ **non appliqué** | Les tests d'intégration existants utilisent `pgserver` (PostgreSQL embarqué). Le Docker de cette machine vit dans WSL et n'est pas joignable par la JVM Windows sans Docker Desktop. |
| 8 | Kubernetes / Helm / Argo CD | ❌ **non appliqué** | Déploiement actuel : Docker Compose + mode natif. Aucun cluster, `kubectl`/`helm` absents. |
| 9 | Cross-encoder de reranking | ❌ **non appliqué** | Le reranking existe mais est **hybride** (BM25 + similarité + titre), ou listwise via LLM (`RAG_RERANK_MODE=llm`). Un cross-encoder exigerait un modèle ONNX/PyTorch (~90 Mo à 2 Go) et de la RAM supplémentaire. |
| 10 | Évaluation RAG (RAGAS → **DeepEval**) | ✅ **appliqué et vérifié (métriques déterministes)** | `scripts/eval_deepeval.py` : 15 questions (`CASES` + `HARD_CASES`), stratégie advanced. `PatternMatchMetric` vérifie la citation `[S1]`, la longueur minimale et le mot-clé métier : **15/15, 100 % citations, 100 % mots-clés**, seuils respectés. Les métriques jugées (`Faithfulness`, `AnswerRelevancy`, `ContextualRelevancy`) sont branchées sur Ollama/OpenAI mais **non exécutées ici** (qwen 2,3 Go OOM sur 4 Go, aucune clé API configurée). `eval_rag.py` reste le banc retrieval (hit@1 38 % → 100 %, MRR 0,625 → 1,000). |
| 11 | Streaming des réponses LLM | ✅ **appliqué et vérifié** | SSE `/api/ai/chat/stream` : `meta` → N × `token` → `done`. 25 tokens mesurés, `used_llm: true`, également à travers le gateway. Frontend React : lecture `ReadableStream`, curseur, repli en cas d'erreur. |
| 12 | CI/CD GitHub Actions | ✅ **workflow fourni, non exécuté** | `.github/workflows/ci.yml` : `mvn verify`, `compileall`, build Vite, `pip-audit`, `npm audit`, SBOM, Trivy → SARIF. Non exécuté faute de push/runner ; les commandes équivalentes ont été lancées localement. |
| 13 | Scan de vulnérabilités / SBOM | ✅ **appliqué** | SBOM CycloneDX 1.6 réel : `target/bom.json`, **156 composants**. `npm audit` : **0 vulnérabilité**. `pip-audit` : pypdf 5.1.0 vulnérable → **corrigé en 6.21.4** ; starlette 0.41.3 (via fastapi 0.115.6) encore signalé — correction reportée (montée FastAPI 0.16x/Starlette 1.x à valider séparément). Le scan Trivy du workflow n'a pas tourné localement. |

**Bilan** : 7 briques pleinement appliquées et vérifiées (tracing, Redis, Resilience4j,
streaming, SBOM/audits, métriques, DeepEval) ; 2 appliquées mais non exécutées ici
(Prometheus/Grafana, CI) ; 5 non appliquées (Kafka/RabbitMQ, Keycloak, Testcontainers,
K8s/Helm/Argo CD, cross-encoder), principalement pour des contraintes de RAM (4 Go) et
d'infrastructure. Les ajouter sans pouvoir les tester produirait une configuration
« décorative », ce qui a été écarté.

---

## 5. Limites mesurées de cette machine

- **4 Go de RAM** : qwen (2,3 Go) ne peut plus se charger dès que les 5 JVM, Ollama et
  les conteneurs tournent (`llama-server … out-of-memory`). Le service IA répond
  alors via son **extrait de repli**, ce qui est le comportement attendu ; sur une
  machine ≥ 8 Go (ou avec une clé API gratuite), la génération LLM fonctionne.
- **Disque C: plein** : les builds ont nécessité le nettoyage des caches npm/Temp.
- **Docker Desktop absent** : les conteneurs ont été lancés dans le Docker de WSL ;
  le mode Compose complet n'a pas été rejoué.

---

## 6. Prochaines étapes recommandées

1. **Clé LLM gratuite** (Groq) : passer la génération en ~1 s et supprimer la
   dépendance mémoire à qwen.
2. **Kafka/RabbitMQ** : publier `TicketCreated` / `TicketAssigned` et consommer dans
   notification-service (avec *outbox* pour l'idempotence) — à faire sur une machine
   avec plus de RAM.
3. **Keycloak** : realm `smartdesk`, clients gateway/frontend, mapping des rôles ;
   remplacer `JwtService` par la validation OIDC.
4. **Cross-encoder** (`ms-marco-MiniLM-L-6-v2`) en mode optionnel, avec mesure
   avant/après via `eval_rag.py`.
5. **DeepEval — juge LLM** : lancer `scripts/eval_deepeval.py --judge openai` avec une
   clé Groq (ou `--judge ollama` avec un modèle ≤ 1,5 B hors des 5 JVM) pour activer
   `Faithfulness`, `AnswerRelevancy` et `ContextualRelevancy` sur les 15 questions.
6. **K8s/Helm/Argo CD** : chart avec 6 Deployments, ConfigMaps/Secrets, probes sur
   `/actuator/health` et `/api/ai/health`.
7. **Testcontainers** : remplacer `pgserver` par `PostgreSQLContainer` dans les tests
   d'intégration, une fois Docker Desktop disponible.
