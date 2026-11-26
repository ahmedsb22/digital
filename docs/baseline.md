# Baseline mesurée — 26/11/2026

Environnement : Windows, Git Bash, Python 3.12.4, Node 22.17, Maven 3.9.9,
PostgreSQL local (pgserver) + pgvector 0.6.2. Docker, kubectl, minikube, kind et
Terraform ne sont **pas installés** sur cette machine.

## 1. Compilation et tests

| Vérification | Commande | Résultat |
|---|---|---|
| Build Java complet | `mvn -q -B -DskipTests clean package` | **exit 0** |
| Tests passerelle LLM | `cd ai-service && python -m pytest -q` | **10 passed** |
| Frontend | `cd frontend && npm run build` | **exit 0** (201,21 kB JS) |
| Python | `python -m compileall -q ai-service/app` | **OK** |
| Kafka embarqué | `mvn -pl services/ticket-service -am -Dtest='TicketEvent*IT' -Dsurefire.failIfNoSpecifiedTests=false test` | **exit 0** |
| E2E plateforme | `python scripts/e2e_test.py` | **30/30** |

## 2. Services locaux

| Service | Port | Santé |
|---|---|---|
| auth-service | 8081 | UP |
| ticket-service | 8082 | UP |
| knowledge-base-service | 8083 | UP |
| notification-service | 8084 | UP |
| api-gateway | 8085 | UP |
| ai-assistant-service | 8000 | `ok`, base `true`, LLM `true` |
| frontend | 3000 | HTTP 200 |

## 3. Parcours vérifiés manuellement

- Profil : `PATCH /api/auth/me` → **200**.
- Chat RAG : `POST /api/ai/chat` → **200**, `request_id` présent, `used_llm: true`.
- Feedback : `POST /api/ai/feedback` → **201**.
- Audit : création de ticket → lignes dans `ticket_db.audit_log`.
- Gouvernance LLM : lignes dans `ai_db.llm_calls` (aucun prompt stocké).
- Reset de mot de passe :
  - demande → **202** (+ jeton en mode démo) ;
  - confirmation → **204** ;
  - login avec le nouveau mot de passe → **200**, ancien → **401** ;
  - rejeu du jeton → **400** ; e-mail inconnu → **202** (pas d'énumération).

## 4. Sauvegarde / restauration

```
bash scripts/backup_db.sh
# 5 dumps : auth_db, ticket_db, kb_db, notification_db, ai_db
bash scripts/restore_db.sh .run/backups/ai_db-<horodatage>.dump ai_db_restore
# SELECT count(*) FROM documents; -> 5
```

## 5. Limites de cette baseline

- **Aucun déploiement Kubernetes / ArgoCD / Terraform** : binaires absents de la machine.
  Les manifestes restent validés statiquement par la CI (`kubeconform`).
- **SonarQube non exécuté** : configuration et job CI ajoutés, token absent.
- **Envoi d'e-mail de reset non branché** : le jeton est généré et testé ; le transport
  SMTP reste à configurer (le mode démo l'expose dans la réponse).
- **Pièces jointes de ticket** : schéma présent, upload non exposé.
- DeepEval n'a pas été rejoué sur cette baseline ; les 15/15 précédents restent la
  référence, mais ne couvrent pas les changements du 26/11.

## 6. Compléments du 26/11/2026 (soir)

| Vérification | Résultat |
|---|---|
| Groq `openai/gpt-oss-120b` via la passerelle | réponse réelle, provider `groq` |
| Pièces jointes : upload / download / delete | 201 / octets identiques / 204 |
| Reset SMTP (serveur local aiosmtpd) | e-mail reçu, jeton extrait, 204, login 200 |
| Purge RGPD (simulation) | exit 0, 0 élément à purger |
| Build frontend avec page `#/reset` | exit 0 |
| Tests passerelle | à rejouer après le changement de fournisseur |

Limites persistantes : SonarQube non exécuté (aucun serveur/token), i18n
complète non réalisée, déploiement K8s/ArgoCD/Terraform impossible sans les
binaires correspondants.
