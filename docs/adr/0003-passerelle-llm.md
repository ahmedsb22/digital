# ADR 0003 — Passerelle LLM multi-fournisseurs avec disjoncteur

## Contexte

Le service IA appelait un fournisseur unique (Ollama), avec un repli local. Ajouter un
fournisseur distant (DeepInfra, Groq…) imposait de modifier le code, et une panne ou un
quota atteint se traduisait par une attente puis une réponse dégradée, sans trace.

## Décision

- Un **registre YAML** (`ai-service/app/llm_providers.yml`) décrit les fournisseurs :
  type (`openai` ou `ollama`), URL, modèle, capacités (`supports_tools`, `supports_json`,
  `supports_stream`), timeout et priorité.
- Une **passerelle** (`llm_gateway.py`) sélectionne les fournisseurs par rôle
  (`default`, `tools`, `rewrite`, `rerank`), dans l'ordre de priorité.
- Un **disjoncteur par fournisseur** : après 3 échecs retentables, il est court-circuité
  pendant 30 s (half-open ensuite).
- Classification des erreurs : `402`, `408`, `409`, `425`, `429`, `5xx` et timeouts sont
  **retentables** (bascule) ; `400`, `401`, `403`, `404` ne le sont pas (configuration).
- Si tous les fournisseurs échouent, `LLMUnavailable` remonte : le RAG renvoie l'extrait
  documentaire le plus pertinent au lieu d'une erreur 500.
- La clé n'est **jamais** dans le code : elle est lue dans la variable nommée par
  `api_key_env` (par défaut `LLM_API_KEY`, fournie par `.env`).

## Alternatives écartées

- **LiteLLM** : dépendance supplémentaire et configuration moins transparente pour un
  PFE ; la passerelle maison reste ~350 lignes testables.
- **Repli uniquement par try/except** (état précédent) : ne protège pas contre les
  appels répétés à un fournisseur en panne et ne produit aucune métrique.

## Conséquences

- **Positives** : ajout d'un fournisseur sans code, bascule prouvée par tests, protection
  contre les pannes prolongées, traçabilité du fournisseur réellement utilisé.
- **Négatives** : le disjoncteur est en mémoire (un seul worker uvicorn) ; l'état est
  perdu au redémarrage ; les coûts/tokens ne sont pas encore journalisés (T05).
- **Preuves** : `ai-service/tests/test_llm_gateway.py` — 10 tests (429, 402, 3 timeouts →
  ouvert, panne totale, 401 non retentable, JSON, tools, streaming, bascule streaming).
