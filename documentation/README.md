# Documentation SmartDesk

Cette documentation décrit **le produit, l'architecture, les flux, les données et les
algorithmes** de SmartDesk. Elle est écrite pour être lue par un jury, un développeur qui
reprend le code, un exploitant qui déploie la stack, ou un data/ML engineer qui veut
comprendre les choix scientifiques.

> Tout ce qui est décrit ici correspond au code du dépôt. Les chiffres proviennent des
> rapports versionnés (`docs/models/`, `docs/baseline.md`, `AUDIT.md`) et des scripts
> d'évaluation. Les limites sont explicites : aucune métrique n'est présentée comme
> meilleure qu'elle ne l'est.

---

## 1. Par où commencer

| Vous êtes… | Parcours conseillé |
|---|---|
| **Jury / relecteur** | [01 — Vue d'ensemble](01-vue-ensemble.md) → [04 — Scénarios](04-scenarios.md) → [09 — RAG](09-ia-rag.md) → [10 — ML & MLOps](10-ml-mlops.md) → [05 — Cas d'utilisation](05-use-cases.md) |
| **Développeur backend** | [02 — Architecture](02-architecture.md) → [06 — Séquences](06-sequences.md) → [07 — Classes](07-classes.md) → [11 — API](11-api.md) → [12 — Sécurité](12-securite.md) |
| **Data / ML engineer** | [08 — Modèle de données](08-data-model.md) → [09 — RAG](09-ia-rag.md) → [10 — ML & MLOps](10-ml-mlops.md) → [14 — Tests & qualité](14-tests-qualite.md) |
| **Ops / DevOps** | [02 — Architecture](02-architecture.md) → [13 — Déploiement](13-deploiement-exploitation.md) → [14 — Tests & qualité](14-tests-qualite.md) |
| **Curieux / débutant** | [15 — Glossaire](15-glossaire.md) → [01 — Vue d'ensemble](01-vue-ensemble.md) → [03 — Workflows](03-workflows.md) |

---

## 2. Carte de la documentation

```mermaid
flowchart TB
    Hub["documentation/README.md<br/>ce hub"]

    subgraph Produit["Comprendre le produit"]
        V["01 · Vue d'ensemble"]
        U["05 · Cas d'utilisation"]
        S["04 · Scénarios"]
    end

    subgraph Technique["Comprendre la technique"]
        A["02 · Architecture"]
        W["03 · Workflows"]
        Q["06 · Séquences"]
        C["07 · Classes"]
        API["11 · API"]
        SEC["12 · Sécurité"]
        DEP["13 · Déploiement"]
    end

    subgraph Intelligence["Comprendre l'IA"]
        D["08 · Modèle de données"]
        R["09 · RAG"]
        ML["10 · ML & MLOps"]
    end

    subgraph Qualite["Vérifier"]
        T["14 · Tests & qualité"]
        G["15 · Glossaire"]
    end

    Hub --> V
    Hub --> A
    Hub --> R
    Hub --> T
    V --> U
    U --> S
    A --> W
    W --> Q
    Q --> C
    C --> API
    API --> SEC
    SEC --> DEP
    D --> R
    R --> ML
    ML --> T
    T --> G
```

---

## 3. Index des fichiers

| Fichier | Ce qu'il contient | Diagrammes |
|---|---|---|
| [01-vue-ensemble.md](01-vue-ensemble.md) | Problème, promesse, acteurs, périmètre, KPI, contraintes | Contexte, parcours acteurs, objectifs |
| [02-architecture.md](02-architecture.md) | Style architectural, conteneurs, composants, communication, ports, défaillances | Contexte, conteneurs, composants, topologie |
| [03-workflows.md](03-workflows.md) | 11 workflows de bout en bout (auth, tickets, KB, RAG, agent, notifications, FinOps, MLOps, CI/CD, RGPD) | Flowcharts, état des tickets |
| [04-scenarios.md](04-scenarios.md) | Scénarios complets avec préconditions, étapes, résultats attendus, erreurs | Parcours, décisions |
| [05-use-cases.md](05-use-cases.md) | Acteurs, diagramme UML de cas d'utilisation, 18 fiches détaillées | Use cases, matrice d'accès |
| [06-sequences.md](06-sequences.md) | Diagrammes de séquence des 10 parcours critiques | 10 séquences |
| [07-classes.md](07-classes.md) | Modèle de domaine par service, modules IA, patrons de conception | 6 diagrammes de classes |
| [08-data-model.md](08-data-model.md) | 6 bases, ER, entrepôt, lineage dbt, migrations, gouvernance | ER, lineage, cycle de vie |
| [09-ia-rag.md](09-ia-rag.md) | RAG, chunking, embeddings, HNSW, hybridation, rerank, prompts, évaluation | Pipeline, décisions, comparaison |
| [10-ml-mlops.md](10-ml-mlops.md) | Dataset, calibration, abstention, métriques, drift, promotion, model card | Cycle MLOps, matrice de confusion, promotion |
| [11-api.md](11-api.md) | Toutes les routes, rôles, codes HTTP, exemples `curl` | Flux d'appel, erreurs |
| [12-securite.md](12-securite.md) | JWT, matrice RBAC, secrets, menaces, RGPD, limites | Chaîne de confiance, menaces |
| [13-deploiement-exploitation.md](13-deploiement-exploitation.md) | Local, Docker, Kubernetes, ArgoCD, CI/CD, observabilité, runbooks | Topologies, pipelines |
| [14-tests-qualite.md](14-tests-qualite.md) | Pyramide, tests Java, E2E, DeepEval, ML, UI, charge, gates CI | Pyramide, gates |
| [15-glossaire.md](15-glossaire.md) | Toutes les notions : donnée, ML, RAG, agent, FinOps, MLOps | Schéma conceptuel |

---

## 4. Conventions

- **Langue** : français ; les identifiants techniques (classes, routes, variables) restent
  en anglais, comme dans le code.
- **Diagrammes** : [Mermaid](https://mermaid.js.org/), rendu natif sur GitHub, GitLab et
  VS Code. Aucune image externe n'est nécessaire.
- **Sources de vérité** :
  - code : `services/`, `ai-service/`, `frontend/` ;
  - schéma : `db/init/`, `**/migrations/`, `data-platform/dbt/` ;
  - métriques : `docs/models/`, `docs/baseline.md`, `AUDIT.md` ;
  - décisions : `docs/adr/`.
- **Statut des affirmations** : ✅ vérifié par un test ou une exécution · ⚠️ partiel ou
  dépendant de l'environnement · ❌ hors périmètre assumé.

## 5. Vue en une image

```mermaid
flowchart LR
    Q["Question métier<br/>« le VPN ne marche plus »"] --> R["Retrieval<br/>pgvector + BM25"]
    R --> C["Contexte<br/>[S1] … [S5]"]
    C --> L["LLM<br/>Groq / Ollama"]
    L --> A["Réponse citée<br/>+ sources"]
    A --> F["Feedback<br/>+1 / -1"]
    F --> ROI["Coût, valeur<br/>v_roi_daily"]
    A -->|"non couvert"| T["Ticket<br/>+ agent"]
    T --> K["Kafka<br/>notification"]
```

## 6. Maintenance de cette documentation

- Mettre à jour le document concerné **dans la même modification** que le code.
- Toute nouvelle route doit apparaître dans [11-api.md](11-api.md) et, si elle change un
  parcours, dans [03-workflows.md](03-workflows.md).
- Toute nouvelle table doit apparaître dans [08-data-model.md](08-data-model.md).
- Toute nouvelle métrique doit être datée et rattachée à un script reproductible.
