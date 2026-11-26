# Fournisseur LLM — état et mode d'emploi

> Document créé le 26/11/2026. Il décrit **uniquement** le branchement du fournisseur
> LLM ; il ne remplace pas `docs/journal.md` (à créer en T01).

## 1. Statut de la clé DeepInfra

| Vérification | Résultat |
|---|---|
| `GET https://api.deepinfra.com/v1/openai/models` | **200** — 180 modèles listés |
| `POST /chat/completions` (Llama 3.1 8B Turbo) | **402** — `You need positive balance to do inference` |
| Streaming SSE | **402** — même erreur, renvoyée en JSON |
| Tool calling | Non testable tant que le solde est nul |

Conclusion : **la clé est authentifiée mais ne peut pas inférer**. Le crédit DeepInfra
doit être rechargé (ou un autre fournisseur configuré). Le code est correct : il tente
l'API, reçoit `LLMUnavailable`, puis bascule sur Ollama.

> La clé a été transmise en clair dans une conversation : la considérer comme exposée et
> la **régénérer** depuis le tableau de bord DeepInfra une fois les tests terminés.

## 2. Où la clé est stockée

- Uniquement dans **`.env`** à la racine, fichier ignoré par Git (`.gitignore` → `.env`).
- `.env.example` ne contient qu'un placeholder vide : `LLM_API_KEY=`.
- Aucun secret dans `docker-compose.yml`, `README.md`, `wiw.md`, le code Python ou les tests.
- Le mode natif charge les variables `LLM_*` de `.env` via `scripts/run-local.sh` ;
  Docker Compose les lit automatiquement.

## 3. Variables

| Variable | Défaut | Rôle |
|---|---|---|
| `LLM_PROVIDER` | `auto` | `auto` : API si clé, sinon Ollama. `api` : API seulement. `ollama` : local seulement. |
| `LLM_API_BASE` | `https://api.deepinfra.com/v1/openai` | Racine compatible OpenAI (le code ajoute `/chat/completions`). |
| `LLM_API_MODEL` | `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo` | Modèle de génération. |
| `LLM_API_KEY` | *(vide)* | Clé du fournisseur. Vide ⇒ Ollama. |
| `LLM_API_TIMEOUT_SECONDS` | `60` | Timeout des appels API. |
| `LLM_MODEL` | `qwen:latest` | Modèle Ollama de repli. |
| `AGENT_MODEL` | `qwen2.5-coder:1.5b` | Modèle de l'agent (doit exposer `tools`). |

Modèles DeepInfra vérifiés dans le catalogue : `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo`,
`meta-llama/Llama-3.3-70B-Instruct-Turbo`, `Qwen/Qwen2.5-72B-Instruct`,
`mistralai/Mistral-Small-24B-Instruct-2501`.

## 4. Vérifier le branchement

```bash
# 1. La clé est-elle acceptée ?
set -a; . ./.env; set +a
curl -s https://api.deepinfra.com/v1/openai/models \
  -H "Authorization: Bearer $LLM_API_KEY" | jq '.data | length'

# 2. Le service voit-il le bon fournisseur ?
curl -s http://localhost:8000/api/ai/health | jq '{llm, llm_provider, llm_model}'

# 3. Une génération réelle (nécessite un solde > 0)
curl -s -X POST http://localhost:8000/api/ai/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Comment me connecter au VPN ?"}' | jq '{provider, model, used_llm, answer}'
```

`GET /api/ai/health` renvoie `llm: true` dès que `GET /models` répond 200 : **cela ne
prouve pas que l'inférence est autorisée**. Un solde nul (402) n'apparaît donc pas dans
la santé ; il se voit à la première génération (`used_llm: false`, réponse = extrait).

## 5. Changer de fournisseur

| Fournisseur | `LLM_API_BASE` | `LLM_API_MODEL` |
|---|---|---|
| DeepInfra | `https://api.deepinfra.com/v1/openai` | `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo` |
| Groq | `https://api.groq.com/openai/v1` | `llama-3.1-8b-instant` |
| OpenRouter | `https://openrouter.ai/api/v1` | `meta-llama/llama-3.1-8b-instruct:free` |
| Mistral | `https://api.mistral.ai/v1` | `mistral-small-latest` |
| Ollama local | `http://localhost:11434` (via `OLLAMA_URL`) | `qwen:latest` |

Aucun changement de code : seules les variables d'environnement bougent.

## 6. Couverture réelle par chemin LLM

| Chemin | Fichier | Utilise la clé ? | Repli |
|---|---|---|---|
| Génération chat (JSON) | `app/llm.py` → `LLMClient.answer` | ✅ | Ollama |
| Génération chat (SSE) | `app/llm.py` → `stream_answer` | ✅ | Ollama si aucun token émis |
| Réécriture de requête | `app/query_rewriting.py` | ❌ Ollama en dur | heuristique déterministe |
| Rerank LLM (`RAG_RERANK_MODE=llm`) | `app/reranker.py` | ❌ Ollama en dur | rerank hybride |
| Agent / function calling | `app/chat_agent.py` | ❌ Ollama en dur | aucune (502/503) |
| Classifieur `/classify` | — | ❌ n'existe pas | — |

C'est exactement le périmètre des tâches **T03** (passerelle générique),
**T04** (brancher RAG + réécriture), **T06** (agent via passerelle, `supports_tools`) et
**T17** (`/classify`). Tant que ces tâches ne sont pas faites, la clé ne couvre que la
génération finale.

## 6.1 Deux démons Ollama sur ce poste (constaté le 26/11/2026)

`http://127.0.0.1:11434` et `http://localhost:11434` ne servent **pas le même magasin de
modèles** :

| Endpoint | Modèles exposés par `/api/tags` |
|---|---|
| `127.0.0.1:11434` (démon Windows) | `qwen2.5:1.5b-instruct`, `nomic-embed-text`, `qwen3:4b`, `qwen:4b` |
| `localhost:11434` / `[::1]` (relais WSL) | `qwen:latest`, `qwen2.5-coder:1.5b`, `mxbai-embed-large` |

Mesures sur le relais WSL :

- `mxbai-embed-large` → **1024 dimensions**, HTTP 200 : embeddings conformes ;
- `qwen:latest` → **HTTP 500, OOM CUDA** (2,3 Go sur 3,5 Go de WSL déjà occupés) ;
- `qwen2.5-coder:1.5b` → **HTTP 200**, réponse correcte : seul modèle de génération
  utilisable sur cette machine.

Le `.env` local est donc aligné sur `LLM_MODEL=qwen2.5-coder:1.5b`, tout en gardant
`mxbai-embed-large` pour les embeddings (même démon). Conséquence : sans crédit DeepInfra,
la génération fonctionne, mais avec un petit modèle orienté code ; la qualité rédactionnelle
est inférieure à `qwen:latest` ou à Llama 3.1 8B. `qwen:latest` reste la valeur par défaut
du dépôt pour une machine ≥ 8 Go.

## 7. Preuve de bon fonctionnement sans crédit

Un faux fournisseur local (`.run/llm_smoke.py`, non versionné) expose
`/v1/models` et `/v1/chat/completions` (JSON + SSE) et fait passer le vrai `LLMClient` :

```bash
cd ai-service && ../.venv/Scripts/python.exe ../.run/llm_smoke.py
```

Résultat attendu : `provider: api:stub-model`, une réponse JSON et un flux
`Bonjour !`. Cela prouve le contrat OpenAI-compatible (en-têtes, parsing, streaming)
indépendamment du solde DeepInfra.

## 8. Sécurité

- Ne jamais coller la clé dans une issue, un commit, un log ou une capture.
- `git check-ignore .env` doit renvoyer `.env`.
- En cas d'exposition : révoquer la clé, en créer une nouvelle, mettre à jour `.env`.
- Pour la CI : utiliser un secret GitHub (`secrets.LLM_API_KEY`), jamais une valeur en clair.
