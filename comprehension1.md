# SmartDesk — Compréhension du projet (simple & claire)

Ce document explique, **sans jargon inutile**, tout le projet : architecture,
acteurs, technologies, notions et scénarios. Diagrammes en ASCII.

---

## 1. Vue d'ensemble

```
Utilisateur (navigateur)
        │
        ▼
[ Frontend React :3000 ]  ──/api/*──►  [ API Gateway :8088 ]  (porte d'entrée, JWT)
                                                │
        ┌───────────────┬───────────────┬──────┴──────┬───────────────┐
        ▼               ▼               ▼             ▼               ▼
  auth-service    ticket-service   kb-service   notification-service  ai-service (FastAPI :8001)
   (comptes)       (tickets)        (documents)   (notifications)      (RAG + LLM + ML)
        │               │               │             ▲
        └───────────────┴───────┬───────┴─────────────┘
                                ▼
                     [ Kafka :9092 ]  (événements ticket → notification)
                                │
                                ▼
                  [ PostgreSQL 16 + pgvector :5433 ]
                   (auth_db, ticket_db, kb_db, notification_db, ai_db, smartdesk_dw)
```

- **Frontend** : ce que l'utilisateur voit.
- **Gateway** : la « porte » unique ; vérifie le jeton (JWT) et achemine.
- **Services** : chacun s'occupe d'un domaine (comptes, tickets, documents, notifications).
- **IA** : répond aux questions (RAG), génère du texte (LLM), classe les tickets (ML).
- **Kafka** : transmet les événements (ex. « ticket créé ») sans coupler les services.
- **PostgreSQL** : stocke les données (une base par service + l'entrepôt `smartdesk_dw`).

---

## 2. Acteurs & rôles

| Acteur | Rôle | Peut |
|---|---|---|
| **Collaborateur** | Utilisateur qui demande de l'aide | créer des tickets, chatter avec l'IA, voir ses demandes |
| **Agent** | Technicien support | traiter les tickets, assigner, résoudre, voir le ROI |
| **Admin** | Administrateur | gérer les utilisateurs/rôles, tout voir |

---

## 3. Les briques (chacune en une phrase)

- **Frontend (React/Vite)** : interface web (pages, chat, tickets, base de connaissances, ROI).
- **API Gateway (Spring Cloud Gateway)** : point d'entrée, sécurité JWT, routage.
- **auth-service** : comptes, rôles, connexion (jeton JWT), réinitialisation mot de passe.
- **ticket-service** : tickets, commentaires, pièces jointes, audit ; publie des événements Kafka.
- **knowledge-base-service** : documents de procédures (import, métadonnées).
- **notification-service** : consomme les événements Kafka et crée les notifications.
- **ai-service (FastAPI)** : RAG (réponses sourcées), passerelle LLM (Groq/Ollama), classifieur ML, FinOps.
- **Kafka** : bus d'événements (producteur/consommateur).
- **PostgreSQL + pgvector** : base relationnelle + recherche vectorielle (embeddings).
- **dbt** : transforme les données dans l'entrepôt `smartdesk_dw` (staging → marts).
- **ML (scikit-learn/MLflow)** : modèle « champion » qui classe les tickets.
- **Observabilité** : Zipkin (traces), Prometheus (métriques), Grafana (tableaux de bord).

---

## 4. Notions clés (simplement)

- **RAG** : l'IA répond en cherchant d'abord dans les documents, puis génère une réponse **sourcée** (`[S1]`, `[S2]`).
- **Embeddings** : représentation numérique d'un texte (mxbai via Ollama) pour comparer les passages.
- **FinOps** : suivi du **coût** des appels LLM (tokens × prix) → `cost_usd`.
- **Valeur nette estimée** : valeur du **temps économisé** (chaque retour positif ≈ 0,5 ticket évité × 25 €/h) **moins le coût LLM**. Négative au début, positive quand les feedbacks positifs compensent le coût.
- **v_roi_daily** : vue temps réel (ai_db) qui agrège coûts/tokens/feedback par jour.
- **Data warehouse (smartdesk_dw)** : entrepôt analytique alimenté par **dbt**.
- **dbt — staging / marts** : `staging` = vues de nettoyage ; `marts` = tables finales (ex. `mart_roi_daily`).
- **Flyway** : migrations SQL versionnées (schéma de la base).
- **MLOps — champion / abstention** : modèle validé ; si la confiance < seuil → `OTHER` (validation humaine).
- **Circuit breaker** : coupe temporairement un fournisseur LLM défaillant, puis bascule.

---

## 5. Scénarios (pas à pas)

### 5.1 Connexion
```
Frontend → Gateway → auth-service (vérifie email/mot de passe) → renvoie un jeton JWT
```

### 5.2 Créer un ticket → notification
```
Frontend → Gateway → ticket-service (crée le ticket)
                         └─ publie TicketEvent sur Kafka (topic ticket-events)
notification-service consomme l'événement → crée la Notification (base)
Frontend (cloche 🔔 / page Notifications) affiche la notification
```

### 5.3 Chat RAG
```
Frontend → Gateway → ai-service
  1. cherche les passages pertinents (pgvector)
  2. (option) réécrit/relance via LLM
  3. génère une réponse sourcée [S1],[S2]
  → journalise llm_calls (tokens + cost_usd)
```

### 5.4 ROI & FinOps
```
Frontend → ai-service /api/ai/roi/* → lit v_roi_daily (temps réel)
Historique complet → mart_roi_daily (dbt, smartdesk_dw)
```

### 5.5 Classifieur de tickets
```
Frontend → ai-service /api/ai/classify → modèle champion → catégorie + confiance
(confiance < seuil → OTHER, l'humain valide)
```

---

## 6. Workflows

### 6.1 Données (FinOps)
```
Appels LLM → llm_calls (ai_db) → v_roi_daily (temps réel) → dashboard ROI
                         └─ dbt → smartdesk_dw.marts.mart_roi_daily (historique)
```

### 6.2 CI/CD (GitHub Actions)
```
push → build (Maven, Frontend, IA) + tests (ml-eval, rag-eval, DeepEval) + images GHCR + Trivy + manifests
```

---

## 7. Où voir / tester
- URLs et commandes : voir **`COMMANDES.md`**.
- Architecture détaillée : **`ARCHITECTURE.md`**.
- Observabilité : Prometheus `:9091`, Grafana `:3001`, Zipkin `:9411`.