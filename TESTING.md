# SmartDesk — guide de test complet

Toutes les URLs et tous les comptes nécessaires pour tester **chaque fonctionnalité**
de la plateforme, en local, en Docker et via la démo publique.

---

## 1. Démo publique (aucune installation)

| Élément | URL |
|---|---|
| Application (frontend + API via proxy) | URL courante : `cat .run/tunnel.url` (actuellement <https://bush-paradise-unlock-discipline.trycloudflare.com>) |
| URL courante du tunnel | lue dans `.run/tunnel.url` |

- Tunnel **Cloudflare Quick** : pas de compte, pas de page d'avertissement, pas de
  limite de 60 minutes. Pour (re)lancer :

  ```bash
  bash scripts/tunnel-cloudflare.sh   # crée le tunnel et écrit .run/tunnel.url
  bash scripts/serve-public.sh        # superviseur : relance si cloudflared tombe
  ```

- Un **Quick Tunnel** Cloudflare n'offre aucune garantie de disponibilité : si
  cloudflared s'arrête, l'URL est perdue. Pour un lien stable, utiliser ngrok avec un
  domaine statique ou un tunnel Cloudflare nommé.
- L'URL `*.trycloudflare.com` change si le tunnel est recréé ; `serve-public.sh` met
  `.run/tunnel.url` à jour. Elle reste valide tant que la machine est allumée et
  cloudflared lancé ; pour un lien fixe, utiliser un tunnel Cloudflare nommé avec un
  domaine (README §11.4) ou une VM Oracle Always Free (§11.5).
- L'ancienne URL ngrok renvoyait **404 « endpoint offline »** : le processus ngrok
  n'était plus lancé et l'URL gratuite change à chaque démarrage.

- Toutes les routes `/api/...` sont servies sous le même domaine : c'est le proxy Vite
  qui les redirige vers le gateway local. La démo n'expose que le frontend ; les ports
  8000/8081-8085 restent privés.

---

## 2. URLs locales (mode natif — `bash scripts/run-local.sh`)

| Service | URL | Notes |
|---|---|---|
| Frontend | <http://localhost:3000> | Vite + proxy `/api` → gateway |
| API gateway | <http://localhost:8085> | 8085 sur ce poste (8080 occupé) |
| Auth service | <http://localhost:8081/actuator/health> | santé uniquement |
| Ticket service | <http://localhost:8082/actuator/health> | santé uniquement |
| Knowledge-base service | <http://localhost:8083/actuator/health> | santé uniquement |
| Notification service | <http://localhost:8084/actuator/health> | santé uniquement |
| Gateway (santé) | <http://localhost:8085/actuator/health> | `{"status":"UP"}` |
| Service IA — Swagger | <http://localhost:8000/docs> | documenté interactif |
| Service IA — OpenAPI | <http://localhost:8000/openapi.json> | schéma JSON |
| Service IA — santé | <http://localhost:8000/api/ai/health> | embeddings, LLM, documents |
| PostgreSQL | `127.0.0.1:51159` | utilisateur `postgres`, sans mot de passe |
| Ollama | <http://localhost:11434> | `qwen:latest`, `mxbai-embed-large` |

Pages du frontend (navigation par hash) : `#dashboard`, `#chat`, `#tickets`, `#kb`,
`#users` (ADMIN uniquement).

> Les services Java n'exposent pas de Swagger (`/v3/api-docs` renvoie une erreur) :
> la seule documentation interactive est celle du service IA, et `TESTING.md`
> décrit toutes les routes du gateway.

---

## 3. URLs Docker (`docker compose up`)

Avec les valeurs **par défaut** :

| Service | URL / port |
|---|---|
| Frontend (nginx) | <http://localhost:3000> |
| API gateway | <http://localhost:8080> |
| Service IA | <http://localhost:8000/docs> |
| PostgreSQL | `localhost:5432` — `support` / `support_pass` |
| Ollama (profil `ollama`) | <http://localhost:11434> |
| Auth / Tickets / KB / Notifications | `localhost:8081` / `8082` / `8083` / `8084` |

Sur ce poste, `.env` décale les ports : **gateway 8088**, **IA 8001**, **PostgreSQL 5433**,
**Ollama 11435**, frontend 3000. En Docker, le frontend est servi par nginx et le proxy
`/api` pointe déjà vers le gateway : aucune variable de build à changer.

Commandes :

```bash
# Stack 100 % Docker (Ollama inclus)
docker compose -f docker-compose.yml -f docker-compose.ollama.yml --profile ollama up -d --build

# Stack Docker avec l'Ollama de l'hôte
docker compose up -d --build

# État / journaux / arrêt
docker compose ps
docker compose logs -f ai-assistant-service
docker compose down
```

---

## 4. Comptes de test

| Rôle | Email | Mot de passe | Accès |
|---|---|---|---|
| **ADMIN** | `admin@smartdesk.io` | `Admin@12345` | tout : utilisateurs, rôles, suppression de tickets et de documents |
| **AGENT** | `agent@smartdesk.io` | `Agent@12345` | tickets (prise en charge), base de connaissances (import, réindexation), statistiques |
| **COLLABORATEUR** | `sara.benali@smartdesk.io` | `User@12345` | ses tickets, assistant IA, notifications |

Un **quatrième compte** peut être créé à tout moment via « Créer un compte » sur la page
de connexion (inscription publique, rôle COLLABORATEUR par défaut).

---

## 5. Scénarios à tester

### 5.1 Collaborateur — `sara.benali@smartdesk.io`

1. **Connexion** : la connexion doit afficher le tableau de bord (KPI tickets, activité).
2. **Assistant IA** (`#chat`) : poser « Comment réinitialiser mon mot de passe oublié ? »
   → réponse rédigée par `qwen:latest`, **sources affichées** (`Procédure de réinitialisation
   du mot de passe`), badge de stratégie `advanced` et temps de réponse.
   Autres questions : « Comment me connecter au VPN ? », « Outlook est bloqué, que faire ? »,
   « Comment installer une imprimante ? » → chaque réponse doit citer au moins un document.
3. **Créer un ticket** : bouton « Nouveau ticket », catégorie `NETWORK`, priorité `HAUTE`.
   → référence `TCK-…`, notification de création, suggestion de procédure par l'IA.
4. **Suivi** : ouvrir son ticket, ajouter un commentaire, vérifier le statut.
5. **Notifications** : cloche en haut à droite, compteur des non-lues, « tout marquer comme lu ».
6. **Contrôle d'accès** : la page « Utilisateurs » ne doit pas apparaître dans le menu ;
   appeler `GET /api/auth/users` avec son jeton doit renvoyer **403**.

### 5.2 Agent — `agent@smartdesk.io`

1. **File de tickets** : voir les tickets de tous les collaborateurs, filtres et recherche.
2. **Prise en charge** : passer un ticket en `IN_PROGRESS`, l'assigner à soi, commenter.
   → le collaborateur reçoit une notification.
3. **Statistiques** : KPI tickets par statut/priorité et délai moyen.
4. **Base de connaissances** (`#kb`) : importer un `.md`, `.txt`, `.pdf` ou `.docx`
   → statut `INDEXED` avec un nombre de chunks > 0.
5. **Recherche sémantique** : rechercher une expression paraphrasée du document importé
   → le document doit remonter (pgvector + HNSW).
6. **Réindexation** : bouton « Réindexer » sur un document existant.
7. **Suppression refusée** : supprimer un document doit renvoyer **403** pour un agent.

### 5.3 Administrateur — `admin@smartdesk.io`

1. **Utilisateurs & rôles** (`#users`) : lister les comptes, changer un rôle
   (COLLABORATEUR ↔ AGENT), activer/désactiver un compte.
2. **Suppression** : supprimer un document de la base de connaissances (**204**) et un
   ticket (**204**).
3. **Statistiques d'accès** : `GET /api/auth/stats` (agents/admins).
4. **Santé IA** : `GET /api/ai/health` → `database: true`, `llm: true`,
   `embedding_provider: ollama:mxbai-embed-large`, `documents: 5`, `chunks: 25`.

### 5.4 Sécurité (tous rôles)

| Test | Attendu |
|---|---|
| `GET /api/tickets` sans jeton | **401** |
| mot de passe erroné | **401** |
| jeton modifié / expiré | **401** |
| `GET /api/auth/users` en COLLABORATEUR ou AGENT | **403** |
| `PATCH /api/tickets/{id}` en COLLABORATEUR | **403** |
| `DELETE /api/kb/documents/{id}` en AGENT | **403** |
| inscription avec un email déjà utilisé | **409** |

---

## 6. Tests par curl (gateway local, port 8085)

```bash
# 1. Connexion et récupération du jeton
TOKEN=$(curl -s -X POST http://localhost:8085/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agent@smartdesk.io","password":"Agent@12345"}' | jq -r .token)

# 2. Profil
curl -s http://localhost:8085/api/auth/me -H "Authorization: Bearer $TOKEN" | jq

# 3. Assistant RAG (réponse + sources)
curl -s -X POST http://localhost:8085/api/ai/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message":"Comment me connecter au VPN ?"}' | jq '.answer, .sources[0].title, .strategy'

# 4. Recherche vectorielle seule
curl -s -X POST http://localhost:8085/api/ai/search \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"query":"réinitialiser mon mot de passe","top_k":5}' | jq '.hits[].title'

# 5. Tickets et statistiques
curl -s http://localhost:8085/api/tickets -H "Authorization: Bearer $TOKEN" | jq 'length'
curl -s http://localhost:8085/api/tickets/stats -H "Authorization: Bearer $TOKEN" | jq

# 6. Import d'un document puis statistiques
printf '# Test\n\n1. Ouvrir le portail.\n2. Valider.\n' > /tmp/test.md
curl -s -X POST http://localhost:8085/api/kb/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F 'title=Document de test' -F 'category=GENERAL' -F 'file=@/tmp/test.md' | jq
curl -s http://localhost:8085/api/kb/stats -H "Authorization: Bearer $TOKEN" | jq

# 7. Contrôle d'accès
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8085/api/tickets
curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $TOKEN" http://localhost:8085/api/auth/users

# 8. Assistant en streaming (SSE) : meta → token(s) → done
curl -N -X POST http://localhost:8085/api/ai/chat/stream \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message":"Comment me connecter au VPN ?"}'

# 9. Métriques Prometheus (une série http_server_requests par service)
for p in 8081 8082 8083 8084 8085; do
  echo -n "$p: "; curl -s http://127.0.0.1:$p/actuator/prometheus | grep -c '^http_server_requests'
done

# 10. Disjoncteur (après arrêt du service IA)
curl -s http://127.0.0.1:8082/actuator/prometheus | grep 'name="aiService"' | grep state
# → state="open" 1.0, not_permitted_calls_total > 0, tickets toujours créés en 201
```

> `/api/ai/health` est public sur le service IA (`http://localhost:8000/api/ai/health`)
> et accessible via le gateway avec un jeton.

---

## 7. Vérifications automatisées (rejouées sur cette session)

| Commande | Résultat mesuré |
|---|---|
| `./.venv/Scripts/python.exe scripts/e2e_test.py` | **30/30 vérifications** — inscription, login, RAG sourcé, historique, tickets, commentaires, notifications, import/indexation, recherche pgvector, 403/204, admin, santé IA |
| `./.venv/Scripts/python.exe scripts/ui_check.py` | **6 pages** (connexion, dashboard, assistant, tickets, KB, utilisateurs), **0 erreur JavaScript, 0 requête échouée** ; captures dans `.run/ui/` |
| `curl /actuator/health` (5 services) + `/api/ai/health` | tous **UP** |
| Connexion publique des 3 comptes | **200** sur le tunnel Pinggy |

Évaluation RAG (`scripts/eval_rag.py --compare`, jeu difficile de 8 paraphrases) :
hit@1 **38 % → 100 %**, hit@5 **88 % → 100 %**, MRR **0,625 → 1,000**, précision@5
**0,450 → 0,675**. La réécriture coûte ~14 s tant que le LLM local ne peut pas se
charger (4 Go de RAM) ; avec un modèle disponible ou une clé API, ce coût tombe à
quelques centaines de ms.

DeepEval (`scripts/eval_deepeval.py --no-judge`, 15 questions) : **15/15 citations
`[S1]`, 100 % de mots-clés métier, 100 % de réponses ≥ 80 caractères**, seuils
respectés (rapport `.run/deepeval.json`). Le juge LLM (`Faithfulness`,
`AnswerRelevancy`, `ContextualRelevancy`) est optionnel et n'a pas tourné ici :
qwen 2,3 Go est OOM avec les 5 JVM sur 4 Go de RAM et aucune clé API n'est configurée.

Observabilité et résilience (mesurées sur cette session) :

| Vérification | Résultat |
|---|---|
| `/actuator/prometheus` sur 8081–8085 | **200**, 6 à 9 séries `http_server_requests` |
| Trace distribuée Zipkin | **3 spans** sur un même `traceId` (gateway ×2 → ticket-service) |
| Cache Redis | clés `kbDocuments::all`, `kbStats::all` ; invalidation à l'import (5 → 6 documents) |
| Disjoncteur IA (service arrêté) | `state="open"`, 5 échecs, 4 appels court-circuités, **7 créations de tickets en 201 (~400 ms)** |
| Streaming SSE | **25 tokens**, `meta` + `done`, `used_llm: true`, également via le gateway |
| SBOM | `target/bom.json`, CycloneDX 1.6, **156 composants** |
| `npm audit --omit=dev` | **0 vulnérabilité** |
| `pip-audit` | pypdf corrigé (5.1.0 → 6.21.4) ; starlette signalé (montée FastAPI à planifier) |

---

## 8. Dépannage

| Symptôme | Cause / solution |
|---|---|
| L'assistant répond « je n'ai pas trouvé d'information » et 0 source | Vérifier `GET /api/ai/health` : si `embedding_provider` vaut `hash:1024`, le service IA ne joint pas l'Ollama attendu. Utiliser `OLLAMA_URL=http://localhost:11434` (et non `127.0.0.1`, capté par le relais WSL sous Windows), puis redémarrer le service IA. Le service recalcule désormais automatiquement les embeddings des chunks avec le fournisseur actif au premier appel : ce message ne doit plus être systématique, la ligne sert à diagnostiquer une qualité de récupération dégradée. |
| `502` / page vide sur l'URL publique | Session Pinggy expirée (60 min) : relancer `bash scripts/tunnel.sh`, ou utiliser `scripts/tunnel-watch.sh` / `scripts/tunnel-ngrok.sh` (pas de coupure). |
| `403` sur une URL de tunnel | Domaine absent de `allowedHosts` dans `frontend/vite.config.js` : les domaines ngrok/trycloudflare/ts.net y sont déjà autorisés. |
| `localhost:8085` refuse la connexion | Stack arrêtée : `bash scripts/run-local.sh`. |
| Port déjà utilisé | Ajuster `GATEWAY_PORT`, `AI_HOST_PORT`, `POSTGRES_HOST_PORT`, `FRONTEND_HOST_PORT` (mode Docker) ou `GATEWAY_PORT` (mode local). |
| Docker très lent / OOM | 7,4 Go de RAM : préférer le mode natif, ou `docker-compose.prebuilt.yml` ; l'image Ollama (~1,6 Go) peut ne pas tenir. |
| Réponse lente (30–60 s) | Génération `qwen:latest` sur CPU ; normal. Réduire avec `RAG_STRATEGY=baseline`. |
