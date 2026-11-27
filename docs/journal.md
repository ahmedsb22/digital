# Journal du projet

## T01 — Baseline, nettoyage, documentation
- Nettoyage racine : `test_rag_*.py` → `ai-service/tests/manual/`, `load_test.py` → `scripts/`, suppression de `inspect_db.py`, `test_doc.txt`, `test_incendie.txt`, `procedure_serveur.txt`.
- Création de `docs/` avec `baseline.md`, `journal.md`, et 3 ADR.
- `.env.example` documentant toutes les variables sans secret.
- Tag `v0-baseline` appliqué.

## T03 — Passerelle LLM multi-fournisseurs
- `ai-service/app/llm_gateway.py` : registre YAML, disjoncteur par fournisseur,
  support JSON/tools/streaming, classification des erreurs (429/402/5xx retentables,
  400/401/403/404 non retentables).
- `ai-service/app/llm_providers.yml` : DeepInfra (priorité 10) + Ollama (priorité 50).
- 10 tests pytest dans `ai-service/tests/test_llm_gateway.py` : 429 → bascule,
  3 timeouts → circuit ouvert, panne totale → LLMUnavailable, 401 non retentable,
  JSON, tools, streaming nominal + bascule.

## Migration réécriture + rerank
- `query_rewriting.py` et `reranker.py` utilisent désormais `llm.json_answer(...)`
  via la passerelle ; repli heuristique/lexical inchangé si LLM indisponible.
