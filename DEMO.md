# SmartDesk — Script de démonstration (soutenance / entretien)

Durée cible : 10 min. Prérequis : stack démarrée (`docker compose --profile core up -d --build`).

## 0. Connexion
- Frontend : http://localhost:3000 — `admin@smartdesk.io` / `Admin@12345`.

## 1. Vue d'ensemble (Dashboard)
- KPIs tickets, base de connaissances, notifications. Montrer la navigation.

## 2. Ticket + suggestion IA (classifieur honnête)
- « Nouveau ticket » → saisir un titre/description.
- Cliquer **« Suggérer la catégorie (IA) »** → montrer la catégorie + confiance.
- Montrer l'**abstention** : une phrase ambiguë → `OTHER` (validation humaine).
- Créer le ticket.

## 3. Assistant RAG (sources citées)
- Poser une question (ex. VPN, Outlook).
- Montrer la réponse **sourcée** `[S1]`, `[S2]` et le streaming.

## 4. ROI & FinOps (temps réel)
- Page **ROI & FinOps** : coût LLM, tokens, valeur nette, graphe quotidien.
- Expliquer `v_roi_daily` (ai_db) et `mart_roi_daily` (dbt, historique).

## 5. Data / MLOps (rigueur)
- `docs/models/classification_report.md` : **F1 synthétique vs réel** + écart assumé.
- `docs/models/model_card.md` : usage, limites, maintenance.
- CI : job **ml-eval** (F1 réel bloquant), **rag-eval** bloquant, DeepEval.

## 6. Technique (si demandé)
- Microservices, gateway JWT, Kafka, pgvector, dbt, observabilité (Grafana/Zipkin).
- `ARCHITECTURE.md` pour le schéma complet.

## Points forts à verbaliser
- Honnêteté scientifique (jeu réel, abstention, écart documenté).
- Fiabilité (migrations corrigées, CI bloquante, tests Testcontainers).
- Maintenabilité (modèle simple interprétable, model card, CI).