# 01 — Vue d'ensemble

## 1. Résumé exécutif

**SmartDesk** est une plateforme interne de support informatique. Elle réunit trois
capacités qui vivent souvent séparées :

1. **une base de connaissances vivante** (procédures internes importées et indexées) ;
2. **un assistant RAG** qui répond à partir de cette base, avec citations, et qui sait
   s'arrêter quand il ne sait pas ;
3. **un flux de tickets** complet (création, affectation, résolution, notifications)
   enrichi par un classifieur ML et un agent capable de créer un ticket.

À cela s'ajoute une couche de **gouvernance FinOps** : chaque appel LLM est mesuré
(tokens, latence, coût, fournisseur, repli) et restitué dans un dashboard ROI.

## 2. Le problème, concrètement

| Problème | Qui souffre | Ce que SmartDesk change |
|---|---|---|
| Les procédures sont dans des fichiers épars | Collaborateur, agent | Un seul corpus indexé, interrogeable en langage naturel |
| Les réponses sont introuvables ou obsolètes | Collaborateur | Réponse sourcée, avec le document et l'extrait |
| Les tickets sont mal catégorisés | Agent, manager | Suggestion ML calibrée + abstention, validation humaine |
| Le support répète les mêmes gestes | Agent | L'agent IA crée le ticket à partir d'une phrase |
| Les LLM coûtent sans être mesurés | Direction, finance | Journal `llm_calls` + dashboard ROI/FinOps |
| Les réponses IA ne sont pas auditables | RSSI, jury | Citations `[S1]…`, sources persistées, pas de prompt stocké |

## 3. Proposition de valeur

```mermaid
flowchart LR
    subgraph Avant["Avant"]
        A1["Question dans un chat<br/>ou un e-mail"]
        A2["Recherche manuelle<br/>dans des PDF"]
        A3["Ticket mal classé"]
        A4["Réponse non traçable"]
    end

    subgraph SmartDesk["Avec SmartDesk"]
        B1["Question en langage naturel"]
        B2["Recherche hybride<br/>vectorielle + lexicale"]
        B3["Réponse citée [S1] [S2]"]
        B4["Classifieur + abstention"]
        B5["Ticket créé par l'agent"]
        B6["Coût et valeur mesurés"]
    end

    A1 --> B1 --> B2 --> B3
    B3 -->|"non couvert"| B5
    A3 --> B4 --> B5
    B3 --> B6
    B5 --> B6
```

**Les trois promesses tenues**

1. **Fondé sur les documents** : le prompt interdit de répondre hors contexte ; chaque
   réponse contient au moins un marqueur `[S1]` et la liste des sources.
2. **Actionnable** : si la base ne couvre pas la question, l'assistant propose un ticket ;
   l'agent peut le créer réellement via un outil.
3. **Mesurable** : coût LLM, tokens, latence, feedback et valeur nette estimée sont
   disponibles en temps réel et dans l'entrepôt.

## 4. Acteurs

| Acteur | Type | Objectif principal | Accès |
|---|---|---|---|
| **Collaborateur** | Humain | Obtenir une réponse ou suivre son ticket | Ses tickets, la base, l'assistant, ses notifications |
| **Agent de support** | Humain | Traiter les tickets, enrichir la base | Tous les tickets, import/réindexation KB, ROI |
| **Administrateur** | Humain | Gérer les comptes, les rôles, supprimer | Tout, y compris utilisateurs et documents |
| **Assistant IA** | Système | Répondre, suggérer, classifier | Lecture du corpus, création de ticket via identité technique |
| **Fournisseur LLM** | Système externe | Générer les réponses | Reçoit uniquement le prompt et le contexte, jamais la base entière |
| **Exploitant / DevOps** | Humain | Déployer, superviser, restaurer | Infrastructure, logs, métriques |
| **Data / ML engineer** | Humain | Entraîner, évaluer, promouvoir | Données, MLflow, rapports |
| **Auditeur / jury** | Humain | Vérifier les choix et les preuves | Documentation, rapports, code |

```mermaid
flowchart TB
    C["Collaborateur"] -->|"pose une question"| SD["SmartDesk"]
    A["Agent de support"] -->|"traite, documente"| SD
    AD["Administrateur"] -->|"gouverne"| SD
    SD -->|"répond, cite, agit"| C
    SD -->|"assiste, notifie"| A
    SD -->|"journalise"| AD
    SD <-->|"prompt + contexte"| LLM["Fournisseur LLM"]
    OPS["Exploitant"] -->|"déploie, observe"| SD
    MLE["Data / ML engineer"] -->|"entraîne, évalue"| SD
```

## 5. Périmètre

### Dans le périmètre (livré et testé)

- Authentification, rôles, profils, reset de mot de passe.
- Cycle de vie complet des tickets, commentaires, pièces jointes, statistiques.
- Base de connaissances multi-formats, ingestion, réindexation, suppression.
- Assistant RAG avec réécriture, hybridation, rerank, citations, streaming.
- Agent avec *function calling* pour créer un ticket.
- Classifieur ML calibré avec abstention.
- Notifications par Kafka et repli HTTP.
- Journal FinOps, vue ROI, mart dbt, dashboard.
- Observabilité (traces, métriques, dashboards), CI/CD, manifestes K8s.
- Tests unitaires, intégration, E2E, évaluation RAG et ML.

### Hors périmètre (assumé)

- Multi-tenant (une organisation par déploiement).
- Application mobile native.
- SSO OIDC / Keycloak (JWT maison).
- Facturation réelle ou paiement.
- Chat temps réel entre agents.
- Recherche web pour l'assistant.
- Support multilingue du classifieur (français uniquement).

## 6. Parcours utilisateur de référence

```mermaid
journey
    title Collaborateur — de la question à la résolution
    section Comprendre
      Se connecter: 5: Collaborateur
      Poser la question: 5: Collaborateur
      Lire la réponse sourcée: 4: Collaborateur
    section Agir
      Créer un ticket si besoin: 3: Collaborateur
      Recevoir la notification: 5: Collaborateur
      Suivre la résolution: 4: Collaborateur
    section Apprendre
      Donner un feedback: 5: Collaborateur
      Consulter l'historique: 4: Collaborateur
```

## 7. Indicateurs clés

| Indicateur | Définition | Valeur mesurée |
|---|---|---|
| **hit@1** | Le bon document est le premier résultat | 88 % (paraphrases difficiles, advanced) |
| **hit@5** | Le bon document est dans les 5 premiers | 100 % (advanced) |
| **MRR** | Rang moyen du premier bon résultat | 0,906 (advanced) |
| **F1 macro réel** | Qualité du classifieur sur 49 exemples manuels | 0,702 |
| **Taux d'abstention** | Tickets volontairement non classés | 7 / 49 |
| **PSI** | Dérive de distribution | 0,0017 → stable |
| **Citations** | Réponses contenant `[S1]` | 15/15 (DeepEval) |
| **E2E** | Vérifications HTTP de bout en bout | 30/30, puis 44/44 |
| **Coût LLM** | Coût estimé par appel | journalisé dans `llm_calls` |

## 8. Contraintes et hypothèses

- **Machine de validation** : Windows 11, 4 Go de RAM, Docker dans WSL2. Les choix
  privilégient donc la légèreté (TF-IDF + LogReg, rerank déterministe, PostgreSQL unique).
- **Confidentialité** : les documents restent dans PostgreSQL ; seul le contexte extrait
  est envoyé à un fournisseur LLM distant, et aucune clé n'est exposée au frontend.
- **Français** : les procédures, prompts et catégories sont en français.
- **Hors ligne** : la plateforme démarre sans clé API ; Ollama et le repli d'embeddings
  garantissent un fonctionnement dégradé mais utile.
- **Pas de données personnelles réelles** dans les jeux d'entraînement et d'évaluation.

## 9. Ce qu'il faut retenir

SmartDesk n'est pas « un chatbot branché sur des PDF ». C'est un **système complet** où
chaque réponse est traçable, chaque action est réelle, chaque coût est mesuré, et chaque
limite est documentée. C'est cette chaîne de bout en bout — et son honnêteté — qui
constitue la valeur du projet.
