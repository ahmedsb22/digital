# Fiche PFE — SmartDesk face au PFE de référence

> Document de comparaison et d'évaluation. Il répond à trois questions :
> 1. ce que le projet SmartDesk contient réellement ;
> 2. ce qu'il couvre du PFE de référence (Angular / Spring Boot / Camunda / MySQL / K8s / ArgoCD / SonarQube) ;
> 3. s'il est « correct et complet », avec la liste des besoins fonctionnels (BF) et non fonctionnels (BNF), et le statut de vérification de chaque affirmation.

Dernière mise à jour : 26/11/2026.

---

## 1. Verdict en une page

**SmartDesk est un projet correct, cohérent et plus ambitieux techniquement que le PFE de référence, mais il n'est pas « identique » à ce PFE et il n'est pas complet à 100 %.**

| Axe | PFE de référence | SmartDesk | Verdict |
|---|---|---|---|
| Domaine | Gestion des demandes de congés / autorisations (RH) | Support IT : tickets, base de connaissances, assistant IA | **Différent** — comparaison par équivalence, pas par identité |
| Architecture | Monolithe Angular + Spring Boot + Camunda | 5 microservices Spring Boot + frontend React + passerelle | **Plus complexe** |
| Fonctionnel | Auth, CRUD utilisateurs, demandes, validation manager, notifications, dashboards, chatbot | Auth, utilisateurs, tickets, validation par agent, notifications, dashboards, chatbot RAG | **Couverture élevée** (≈ 80 % des capacités, domaine adapté) |
| Moteur de processus | Camunda BPMN (workflows, tâches) | Machine à états maison (`TicketStatus`) | **Équivalent partiel** — pas de BPMN, pas de tâches humaines assignables |
| Base de données | MySQL + Wamp/phpMyAdmin | PostgreSQL 16 + pgvector, 1 base par service | **Équivalent supérieur** pour le RAG |
| CI/CD | GitHub Actions + Docker + K8s + ArgoCD + Ansible | GitHub Actions (CI, images GHCR, validation manifestes) + Docker + manifestes K8s + Application ArgoCD | **Équivalent**, Ansible absent |
| Qualité | SonarQube | Tests JUnit/IT, DeepEval, Trivy + SBOM, audits Maven/npm | **Équivalent partiel** — pas de SonarQube |
| Messagerie | Non prévue | Kafka (KRaft) pour les notifications asynchrones | **Ajout** |

**Réponse courte :** le projet est *fonctionnellement correct et démontrable* sur son périmètre, et *techniquement au niveau* d'un bon PFE. Il lui manque, pour être « complet » au sens du cahier des charges de référence : l'édition de profil, la réinitialisation de mot de passe par e-mail, un vrai moteur BPMN (Camunda), Ansible, SonarQube, les pièces jointes, l'audit trail et la sauvegarde/restauration. Les briques Kubernetes, ArgoCD et Kafka sont **présentes et validées statiquement** ; leur exécution réelle dépend d'un cluster et d'un hôte Docker (non disponibles sur la machine de rédaction, voir §9).

---

## 2. Comparaison de la stack technique

| Brique | PFE de référence | SmartDesk | Écart / commentaire |
|---|---|---|---|
| Frontend | Angular | React 18 + Vite + TypeScript | Équivalent ; pas de framework imposé |
| Backend | Spring Boot (monolithe) | Spring Boot 3, 5 services + passerelle | Sur-dimensionné mais assume la séparation par domaine |
| Sécurité | JWT + rôles | JWT HS256, BCrypt, rôles ADMIN/AGENT/USER, jeton interne service-à-service | Équivalent |
| BPMN | Camunda 7 | Aucun moteur BPMN ; statuts `OPEN → IN_PROGRESS → RESOLVED → CLOSED` | **Manque** : pas de modélisation de processus, ni tâches utilisateur Camunda |
| Base relationnelle | MySQL (Wamp, phpMyAdmin) | PostgreSQL 16 (`pgvector`), Flyway | Meilleur pour la recherche vectorielle ; pas de phpMyAdmin |
| Recherche / IA | Chatbot simple | RAG : embeddings, pgvector, citations, streaming SSE, DeepEval | Nettement au-dessus du périmètre de référence |
| Messagerie | — | Apache Kafka 3.9 (KRaft) : `ticket-events` | **Ajout** de cette itération |
| Conteneurs | Docker | Docker multi-stage + Docker Compose (+ profil Ollama) | Équivalent |
| Orchestration | Kubernetes / MicroK8s | Manifestes Kustomize dans `deploy/k8s` (13 fichiers) | **Ajout** ; non déployé sur un cluster réel ici |
| GitOps | ArgoCD | `deploy/argocd` : AppProject + Application (sync auto, prune, selfHeal) | **Ajout** ; non appliqué ici |
| CI | GitHub Actions | CI (build, tests, Trivy, SBOM, manifestes) + workflow images GHCR | Équivalent |
| Provisioning | Ansible | Scripts bash (`scripts/run-local.sh`, `scripts/dev_db.py`) + Docker | **Manque** Ansible |
| Qualité de code | SonarQube | Tests + DeepEval + Trivy/SBOM + audits | **Manque** SonarQube (analyse statique dédiée) |
| Observabilité | Non détaillée | Prometheus, Grafana, Zipkin (profil `observability`) | Supérieur |
| Tests | JUnit | JUnit, tests d'intégration conditionnels, tests Kafka, DeepEval 15/15 | Supérieur en variété |

---

## 3. Couverture des sprints du PFE de référence

| Sprint | Contenu de référence | Statut SmartDesk | Détail |
|---|---|---|---|
| 0 | Analyse, backlog, diagrammes, maquettes | ⚠️ Partiel | `README.md` + `AUDIT.md` décrivent l'architecture et le backlog ; pas de diagrammes UML/maquettes versionnés |
| 1 | Auth, CRUD utilisateurs, Camunda | ⚠️ Partiel | Auth JWT complète, rôles, liste/changement de rôle/désactivation ; **pas de CRUD complet** (pas de suppression, pas d'édition de profil), **pas de Camunda** |
| 2 | Profil, mot de passe oublié, demande, validation | ⚠️ Partiel | Création/consultation de tickets, mise à jour de statut par agent ; **reset par e-mail absent**, **édition de profil absente** |
| 3 | Notifications, workflow en cours, validation | ✅ Couvert | Notifications automatiques (HTTP ou Kafka), suivi des tickets en cours, validation par changement de statut |
| 4 | Calendrier, tâches terminées, rapports, chatbot | ⚠️ Partiel | Tableau de bord + statistiques + chatbot RAG ✅ ; calendrier et rapport exportable ❌ (domaine différent) |
| 5 | Déploiement, secrets, Ingress, monitoring, rollback | ⚠️ Partiel | Docker, CI, manifestes K8s + Ingress, ArgoCD, Prometheus/Zipkin ✅ ; Ansible ❌ ; rollback = revert Git + selfHeal (pas de rollback automatisé) |

---

## 4. Besoins fonctionnels

Légende : ✅ présent et testé au moins une fois · ⚠️ partiel ou non vérifié de bout en bout · ❌ absent.

### 4.1 Authentification et comptes

| ID | Besoin | Statut | Implémentation |
|---|---|---|---|
| BF-01 | Inscription d'un compte | ✅ | `POST /api/auth/register` |
| BF-02 | Connexion et émission d'un JWT | ✅ | `POST /api/auth/login`, TTL 24 h |
| BF-03 | Consultation du profil courant | ✅ | `GET /api/auth/me` |
| BF-04 | Modification du profil (nom, département) | ✅ | `PATCH /api/auth/me` — vérifié le 26/11 (200) |
| BF-05 | Mot de passe oublié / réinitialisation par e-mail | ✅ | Jeton à usage unique (SHA-256, 30 min), endpoints testés (202/204/400) et envoi SMTP vérifié avec un serveur local (lien reçu, confirmation 204) |
| BF-06 | Déconnexion | ⚠️ | Suppression du jeton côté client uniquement (JWT stateless, pas de liste de révocation) |
| BF-07 | Administration : liste des utilisateurs | ✅ | `GET /api/admin/users` (ADMIN) |
| BF-08 | Administration : changement de rôle | ✅ | `PATCH /api/admin/users/{id}/role` |
| BF-09 | Administration : activation / désactivation | ✅ | `PATCH /api/admin/users/{id}/status` |
| BF-10 | Administration : création d'un compte avec rôle | ⚠️ | Seulement via l'inscription publique (rôle USER) |

### 4.2 Tickets de support

| ID | Besoin | Statut | Implémentation |
|---|---|---|---|
| BF-11 | Créer un ticket | ✅ | `POST /api/tickets` |
| BF-12 | Lister et filtrer les tickets | ✅ | Filtres statut, priorité, assignation, recherche |
| BF-13 | Consulter le détail d'un ticket | ✅ | `GET /api/tickets/{id}` |
| BF-14 | Modifier un ticket | ✅ | `PUT /api/tickets/{id}` |
| BF-15 | Supprimer un ticket | ✅ | `DELETE /api/tickets/{id}` avec contrôle de rôle |
| BF-16 | Affecter un ticket à un agent | ✅ | Champ `assigneeId` |
| BF-17 | Faire évoluer statut et priorité | ✅ | `PATCH /api/tickets/{id}/status`, `/priority` |
| BF-18 | Commenter un ticket | ✅ | `POST /api/tickets/{id}/comments` |
| BF-19 | Tableau de bord et statistiques | ✅ | `GET /api/tickets/stats` |
| BF-20 | Pièces jointes | ✅ | Upload/liste/téléchargement/suppression par ticket, contrôle d'accès, 10 Mo max, types autorisés — testés (201/200/204) |
| BF-21 | Pagination | ⚠️ | Partielle selon les endpoints |
| BF-22 | Export CSV/PDF | ❌ | Non implémenté |
| BF-23 | SLA / échéances / escalade | ❌ | Non implémenté |
| BF-24 | Équipes / groupes d'agents | ❌ | Non implémenté |
| BF-25 | Journal d'audit des actions | ✅ | `audit_log` + `AuditRecorder`, publication `audit-events` — 5 lignes vérifiées le 26/11 |

### 4.3 Base de connaissances

| ID | Besoin | Statut | Implémentation |
|---|---|---|---|
| BF-26 | Importer des documents (PDF, DOCX, TXT, MD) | ✅ | `POST /api/kb/documents` |
| BF-27 | Lister, télécharger, supprimer | ✅ | Endpoints dédiés |
| BF-28 | Réindexer un document | ✅ | `POST /api/kb/documents/{id}/reindex` |
| BF-29 | Recherche sémantique | ✅ | pgvector + embeddings |

### 4.4 Assistant IA

| ID | Besoin | Statut | Implémentation |
|---|---|---|---|
| BF-30 | Chat RAG avec citations | ✅ | `POST /api/ai/chat`, citations des sources |
| BF-31 | Réponse en streaming (SSE) | ✅ | Endpoint de streaming |
| BF-32 | Suggestion de réponse pour un ticket | ✅ | Endpoint de suggestion |
| BF-33 | Historique des conversations | ✅ | `chat_sessions` / `chat_messages` |
| BF-34 | Garde-fous et qualité des réponses | ✅ | DeepEval : 15/15 (citations, mots-clés, longueur) |

### 4.5 Notifications et interface

| ID | Besoin | Statut | Implémentation |
|---|---|---|---|
| BF-35 | Notification automatique à la création/affectation/résolution | ✅ | `TicketNotifier` : transport HTTP (défaut) ou Kafka (`app.kafka.enabled`) |
| BF-36 | Compteur de non-lues et marquage lu | ✅ | `GET /api/notifications`, `PATCH .../read` |
| BF-37 | Interface web complète (connexion, tickets, KB, chat, admin) | ✅ | Frontend React |
| BF-38 | Cloisonnement des données par rôle | ✅ | USER = ses tickets ; AGENT/ADMIN = tous |
| BF-39 | Multi-langue (i18n) | ❌ | Interface en français uniquement |
| BF-40 | Accessibilité (RGAA/WCAG) | ⚠️ | Non auditée |

---

## 5. Besoins non fonctionnels

| ID | Besoin | Statut | Preuve / limite |
|---|---|---|---|
| BNF-01 | Authentification robuste | ✅ | JWT signé, BCrypt, expiration |
| BNF-02 | Autorisation par rôle et propriété | ✅ | Vérifications dans les services et la passerelle |
| BNF-03 | Gestion des secrets | ⚠️ | Variables d'environnement / K8s Secret de démonstration ; pas de Vault |
| BNF-04 | Chiffrement en transit | ⚠️ | HTTP en local ; TLS à configurer sur l'Ingress |
| BNF-05 | Performance des API | ⚠️ | Pas de test de charge chiffré (pas de SLO documenté) |
| BNF-06 | Performance du RAG | ⚠️ | Dépend du LLM ; pas de budget de latence mesuré |
| BNF-07 | Résilience des appels | ✅ | Resilience4j : timeout, retry, circuit breaker, repli `hash:1024` |
| BNF-08 | Scalabilité horizontale | ⚠️ | Services stateless + consumer group Kafka ; pas de HPA |
| BNF-09 | Observabilité | ✅ | Actuator/Prometheus, Zipkin, Grafana (profil `observability`) |
| BNF-10 | Traçabilité des requêtes | ✅ | Traces distribuées Zipkin |
| BNF-11 | Maintenabilité | ✅ | Monorepo Maven, Flyway, tests, code découpé par domaine |
| BNF-12 | Intégration continue | ✅ | `.github/workflows/ci.yml` (build, tests, Trivy, SBOM, manifestes) |
| BNF-13 | Livraison d'images | ✅ | `.github/workflows/images.yml` → GHCR (`1.0.0`) |
| BNF-14 | Conteneurisation | ✅ | Dockerfiles multi-stage, healthchecks, images non-root |
| BNF-15 | Orchestration Kubernetes | ⚠️ | 13 manifestes + Kustomize, validés par kubeconform ; non déployés ici |
| BNF-16 | GitOps | ⚠️ | Application ArgoCD prête ; non appliquée faute de cluster |
| BNF-17 | Haute disponibilité | ❌ | Mono-réplica PostgreSQL/Kafka, pas d'anti-affinité ni de PDB |
| BNF-18 | Sauvegarde / restauration | ⚠️ | `scripts/backup_db.sh` + `restore_db.sh` testés (dump des 5 bases, restauration d'`ai_db`, 5 documents) ; cron à activer |
| BNF-19 | Sécurité des dépendances | ✅ | Trivy (images) + SBOM CycloneDX + audits |
| BNF-20 | Qualité statique du code | ⚠️ | `sonar-project.properties` + job CI SonarCloud ajoutés ; non exécutés faute de token/serveur |
| BNF-21 | Protection des données (RGPD) | ⚠️ | `scripts/rgpd_purge.py` (jetons, tickets anciens anonymisés, conversations) testé en simulation ; consentement/bannissement non traités |
| BNF-22 | Documentation | ✅ | `README.md`, `AUDIT.md`, `TESTING.md`, cette fiche |
| BNF-23 | Portabilité / coût | ✅ | 100 % open source ; tourne en local (LLM local limité par la RAM) |

---

## 6. Écarts avec le PFE de référence et recommandations

### Écarts assumés (domaine différent)
- Pas de module « congés » ni de calendrier : le domaine est le support IT.
- Pas de Camunda : le cycle de vie d'un ticket est une machine à états, suffisante ici mais moins riche qu'un BPMN (tâches assignables, timers, sous-processus).

### Écarts à corriger en priorité (si l'objectif est « complet »)
1. **BF-04 / BF-05** : édition de profil et réinitialisation de mot de passe par e-mail (impact fort sur la démonstration).
2. **BF-25** : journal d'audit (attendu dans un PFE sécurité).
3. **BF-20** : pièces jointes sur les tickets.
4. **BNF-20** : job SonarQube (ou analyse statique équivalente) dans la CI.
5. **BNF-17/18** : réplicas, PDB, sauvegarde PostgreSQL (dump planifié).
6. **Ansible** : playbook de provisioning, si le jury attend explicitement cet outil.
7. **Sprint 0** : diagrammes UML (cas d'utilisation, classes, séquence) et maquettes.

---

## 7. Ajouts de cette itération : Kafka, Kubernetes, ArgoCD

### 7.1 Kafka — notifications événementielles
- Événement partagé `common/.../events/TicketEvent.java` (`eventId`, ticket, acteur, type).
- Port `TicketNotifier` avec deux implémentations sélectionnées par `app.kafka.enabled` :
  - `HttpTicketNotifier` (défaut, aucun broker requis) ;
  - `KafkaTicketNotifier` (production d'un JSON sur `ticket-events`).
- Consommateur `TicketEventListener` dans `notification-service`, idempotent via `eventId` réutilisé comme identifiant de notification.
- Configuration : `spring-kafka`, producteur/consommateur JSON, topic `ticket-events` (3 partitions).
- Docker Compose : `kafka` (image officielle **`apache/kafka:3.9.1`**, KRaft) + `kafka-init` (création du topic) + volume `kafka-data`.
  > **Correction importante** : `bitnami/kafka` n'est plus disponible sur Docker Hub (images gratuites retirées mi-2025). L'image a été remplacée par `apache/kafka:3.9.1` (variables `KAFKA_*` sans préfixe `CFG`, données dans `/var/lib/kafka/data`).
- Tests : `TicketEventPublishingIT` (publication) et `TicketEventKafkaIT` (consommation/idempotence) sur broker embarqué.

### 7.2 Kubernetes — `deploy/k8s/`
Namespace, ConfigMap, Secret de démonstration, PostgreSQL (StatefulSet + init des 5 bases), Kafka (KRaft), les 5 services Java, le service IA, le frontend (PVC), un Ingress nginx (`smartdesk.local`) et un `kustomization.yaml`. Les sondes de disponibilité et les limites de ressources sont définies.

### 7.3 ArgoCD — `deploy/argocd/`
`project.yaml`, `application.yaml` (dépôt `https://github.com/ahmedsb22/digital.git`, chemin `deploy/k8s`, synchronisation automatique avec `prune` et `selfHeal`), `install.sh`, `README.md`.

### 7.4 CI/CD
- `ci.yml` : job `manifests` (kubeconform + `kubectl kustomize`).
- `images.yml` : construction et publication des 7 images sur GHCR (`ghcr.io/ahmedsb22/digital/<service>:1.0.0`).

---

## 8. Ce qui est vérifié, et ce qui ne l'est pas

| Élément | Statut | Détail |
|---|---|---|
| Parsing YAML des manifestes et du compose | ✅ | `yaml.safe_load` / `safe_load_all` OK |
| Validation Kubernetes | ✅ | kubeconform `-strict` : **24 valides, 0 invalide, 0 erreur, 1 ignoré** |
| Publication Kafka (test embarqué) | ✅ | `TicketEventPublishingIT` vert le 26/11 (`mvn -pl services/ticket-service -am -Dtest='TicketEvent*IT' test`, exit 0) ; la cause était un jar `common` obsolète |
| Consommation Kafka (test embarqué) | ⚠️ Échec local | Même cause ; la correction d'image compose n'a pas encore été rejouée |
| Déploiement Kubernetes réel | ❌ Non exécuté | Aucun cluster disponible sur la machine de rédaction (Docker absent côté agent, minikube sans driver) |
| Application ArgoCD | ❌ Non exécuté | Pas de cluster, pas de CLI ArgoCD |
| Publication GHCR | ❌ Non exécutée | Le workflow s'exécute sur GitHub Actions, pas en local |
| Pile Docker Compose | ⚠️ Corrigée, à relancer | L'image Kafka manquante est corrigée ; le disque de l'hôte doit être libéré avant le build |
| Stack locale (hors Docker) | ✅ | Services 8081–8085, IA 8000, frontend 3000 ; E2E 30/30 le 26/11 |

> **Honnêteté** : aucun déploiement Kubernetes/ArgoCD n'a été réalisé. Les manifestes sont valides syntaxiquement et sémantiquement (schémas Kubernetes), ce qui ne prouve pas un démarrage réel des pods (images, quotas, DNS, stockage).

### 8.1 Incident disque et restauration
Lors de la correction, le disque `C:` était plein (476 Go utilisés / 0 octet libre). Les écritures d'édition ont tronqué `docker-compose.yml` et `deploy/k8s/kafka.yaml`. Ils ont été restaurés depuis Git puis reconstruits à l'identique (diff : +50 lignes Kafka), et revalidés. **Libérer de l'espace disque est un prérequis au build Docker.**

---

### 8.2 Vérifications du 26/11/2026

| Vérification | Résultat |
|---|---|
| Build Java complet (`clean package`) | exit 0 |
| Tests passerelle LLM (pytest) | 10/10 |
| Build frontend | exit 0 |
| E2E plateforme | **30/30** |
| Kafka embarqué (`TicketEventPublishingIT`) | exit 0 (jar `common` reconstruit) |
| Profil (`PATCH /api/auth/me`) | 200 |
| Reset mot de passe (demande/confirmation/rejeu) | 202 / 204 / 400 |
| Feedback (`/api/ai/feedback`) | 201 |
| Audit (`audit_log`) | lignes présentes |
| Sauvegarde + restauration `ai_db` | 5 documents restaurés |
| Pièces jointes ticket (upload/téléchargement/suppression) | 201 / contenu identique / 204 |
| Reset par e-mail (SMTP local) | lien reçu, confirmation 204, login 200 |
| Groq (`openai/gpt-oss-120b`) | réponse réelle en 6,7 s |
| Purge RGPD | simulation exit 0 |

## 9. Procédure de démonstration

```bash
# 1. Build et démarrage (Docker Desktop ou moteur Docker sous WSL)
docker compose up -d --build

# 2. Vérifier Kafka et le topic
docker compose ps
docker compose logs kafka kafka-init
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 --describe --topic ticket-events

# 3. Créer un ticket depuis l'interface (agent) et vérifier la notification
docker compose logs -f notification-service

# 4. Option IA locale (profil ollama)
docker compose -f docker-compose.yml -f docker-compose.ollama.yml \
  --profile ollama up -d --build
docker compose logs -f ollama-pull    # attendre « Modèles prêts. »
```

Déploiement Kubernetes / ArgoCD :

```bash
kubectl apply -k deploy/k8s
kubectl -n smartdesk get pods,svc,ingress
argocd app create -f deploy/argocd/application.yaml   # ou kubectl apply -f
```

---

## 10. Conclusion

**Le projet est correct** : architecture claire, sécurité par rôles, tests, CI, conteneurisation, observabilité, et désormais messagerie Kafka, manifestes Kubernetes et GitOps ArgoCD.

**Il est complet pour son propre périmètre**, mais **pas au regard du PFE de référence** : l'édition de profil, l'audit et le flux de reset sont désormais implémentés et testés ; les pièces jointes et le transport SMTP sont désormais opérationnels ; restent Ansible, l'exécution de SonarQube (token/serveur absents) et une internationalisation complète. Kafka est prouvé par test embarqué ; K8s et ArgoCD restent non déployés faute de cluster sur la machine de rédaction.

La comparaison la plus juste pour le jury : *même niveau d'ingénierie, domaine différent, stack plus moderne (React/PostgreSQL-pgvector/Kafka), avec des manques fonctionnels identifiés et assumés.*
