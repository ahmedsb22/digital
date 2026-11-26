# Journal d'ingénierie

## 2026-11-26 — T01 : baseline et nettoyage

- Racine nettoyée : scripts manuels déplacés dans `ai-service/tests/manual/`,
  `load_test.py` dans `scripts/`, fichiers de test obsolètes supprimés
  (`inspect_db.py`, `test_doc.txt`, `test_incendie.txt`, `procedure_serveur.txt`).
- `docs/adr/` créé (architecture, RAG avancé, passerelle LLM).
- Preuves : build Maven complet, `pytest` 10/10, build frontend, E2E 30/30.
- **Écart assumé** : le tag `v0-baseline` n'a pas été créé après les corrections du
  26/11, car la baseline documentée inclut déjà ces corrections ; le tag sera posé
  sur l'état validé final.

## 2026-11-26 — T03 : passerelle LLM

- `ai-service/app/llm_gateway.py` : registre YAML, clients OpenAI-compatible et Ollama,
  disjoncteur par fournisseur, bascule sur `402/408/409/425/429/5xx` et timeouts.
- `ai-service/app/llm_providers.yml` : DeepInfra (priorité 10) puis Ollama (50).
- `llm.py`, `query_rewriting.py`, `reranker.py` passent par la passerelle.
- Tests `ai-service/tests/test_llm_gateway.py` : 10 tests, dont 3 timeouts → circuit
  ouvert, panne totale → `LLMUnavailable`, 401 non retentable, JSON, tools, streaming.
- Preuve réelle : DeepInfra répond `402` (solde nul) → repli Ollama, réponse `OK`.

## 2026-11-26 — Corrections de la stack

- `main.py` : `try` imbriqué supprimé, `os` importé (CORS configurable).
- `AuditRecorder` : construction `AuditEvent.of(...)` corrigée (échec de compilation).
- Compose : profils `core` appliqués une seule fois par service, doublons supprimés.
- Passerelle : routes `/api/auth/internal/**` bloquées avant la liste publique.
- KB : health Redis désactivé quand `CACHE_TYPE=simple`.
- `run-local.sh` : répertoires `.run/logs` et `.run/pids` garantis.

## 2026-11-26 — Reset de mot de passe

- Endpoints publics `POST /api/auth/password-reset/{request,confirm}`.
- Jeton 32 octets, empreinte SHA-256 en base, expiration 30 min, usage unique.
- Réponse neutre (pas d'énumération de comptes) ; jeton exposé uniquement avec
  `PASSWORD_RESET_EXPOSE_TOKEN=true` (démonstration).
- Preuves : 202 → 204 → login 200 ; ancien mot de passe 401 ; rejeu 400.

## 2026-11-26 — Sauvegarde / restauration

- `scripts/backup_db.sh` (pg_dump custom, rétention 7 jours) et
  `scripts/restore_db.sh` (pg_restore --clean).
- Preuve : 5 dumps produits, restauration d'`ai_db` dans `ai_db_restore`,
  `documents = 5`, base de test supprimée.

## Reste à faire (honnêtement)

- Déploiement réel minikube/kind/ArgoCD : impossible sans Docker/cluster sur cette machine.
- `terraform apply` : Terraform absent ; le fichier Oracle A1.Flex reste non appliqué.
- SonarQube : job ajouté, jamais exécuté faute de token.
- SMTP du reset, upload des pièces jointes, i18n/accessibilité, RGPD.
