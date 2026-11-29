# 08 — Modèle de données

## 1. Vue d'ensemble

SmartDesk applique **une base par service**. Aucune jointure SQL ne traverse deux
domaines : les identifiants sont des UUID, et les données sont recopiées de manière
contrôlée (dénormalisation assumée) pour éviter les couplages.

| Base | Propriétaire | Contenu | Migrations |
|---|---|---|---|
| `auth_db` | auth-service | utilisateurs, jetons de reset | Flyway |
| `ticket_db` | ticket-service | tickets, commentaires, pièces jointes | Flyway |
| `kb_db` | knowledge-base-service | documents, métadonnées | Flyway |
| `notification_db` | notification-service | notifications | Flyway |
| `ai_db` | ai-assistant-service | chunks, conversations, `llm_calls`, feedback | SQL versionné maison (checksums) |
| `smartdesk_dw` | dbt | staging + marts ROI | dbt |

Toutes les bases vivent dans **une seule instance PostgreSQL 16** (contrainte de
ressources), mais restent logiquement isolées.

```mermaid
flowchart LR
    A[("auth_db")] -.->|"UUID user_id"| T[("ticket_db")]
    A -.->|"UUID user_id"| N[("notification_db")]
    A -.->|"UUID user_id"| AI[("ai_db")]
    T -.->|"doc_id / ticket_id"| K[("kb_db")]
    T -.-> DW[("smartdesk_dw")]
    AI -.-> DW
```

---

## 2. `auth_db`

```mermaid
erDiagram
    USERS {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar role
        varchar department
        boolean active
        timestamptz created_at
    }

    PASSWORD_RESET_TOKENS {
        uuid id PK
        uuid user_id FK
        varchar token_hash
        timestamptz expires_at
        boolean used
        timestamptz created_at
    }

    USERS ||--o{ PASSWORD_RESET_TOKENS : "émet"
```

| Contrainte | Rôle |
|---|---|
| `email` unique | Un compte par adresse |
| `role` ∈ {COLLABORATOR, AGENT, ADMIN} | Autorisation |
| `active` | Désactivation sans suppression |
| `password_hash` BCrypt | Jamais renvoyé par l'API |
| `token_hash` | Le jeton brut n'est jamais stocké |

---

## 3. `ticket_db`

```mermaid
erDiagram
    TICKETS {
        uuid id PK
        varchar reference UK
        varchar title
        text description
        varchar category
        varchar priority
        varchar status
        uuid created_by_id
        varchar created_by_name
        varchar created_by_email
        uuid assigned_to_id
        varchar assigned_to_name
        text ai_suggestion
        text resolution_note
        timestamptz created_at
        timestamptz updated_at
        timestamptz resolved_at
    }

    TICKET_COMMENTS {
        uuid id PK
        uuid ticket_id FK
        uuid author_id
        varchar author_name
        text content
        timestamptz created_at
    }

    TICKET_ATTACHMENTS {
        uuid id PK
        uuid ticket_id FK
        varchar stored_name
        varchar original_name
        varchar content_type
        bigint size_bytes
        uuid uploaded_by
        timestamptz created_at
    }

    TICKETS ||--o{ TICKET_COMMENTS : "contient"
    TICKETS ||--o{ TICKET_ATTACHMENTS : "possède"
```

**Dénormalisation volontaire** : `created_by_name`, `created_by_email`,
`assigned_to_name` sont recopiés pour que le ticket reste lisible même si l'utilisateur
est renommé ou désactivé, sans appel inter-services à chaque affichage.

**Index** : statut, priorité, créateur, assigné, référence.

---

## 4. `kb_db`

```mermaid
erDiagram
    DOCUMENTS {
        uuid id PK
        varchar title
        varchar category
        varchar stored_filename
        varchar original_filename
        varchar content_type
        bigint size_bytes
        uuid uploaded_by_id
        varchar uploaded_by_name
        varchar status
        int chunk_count
        varchar embedding_provider
        text error_message
        timestamptz created_at
        timestamptz updated_at
    }
```

Le fichier binaire est sur le volume `kb-storage` ; la base ne contient que les
métadonnées. La suppression est coordonnée : fichier + index `ai_db` + ligne `kb_db`.

---

## 5. `notification_db`

```mermaid
erDiagram
    NOTIFICATIONS {
        uuid id PK
        uuid user_id
        varchar type
        varchar title
        text message
        uuid ticket_id
        boolean read_flag
        timestamptz created_at
    }
```

**Clé primaire = `eventId`** : c'est ce qui rend le consommateur Kafka idempotent.

---

## 6. `ai_db`

```mermaid
erDiagram
    DOCUMENTS {
        uuid doc_id PK
        text title
        text category
        text filename
        int chunk_count
        text provider
        timestamptz created_at
    }

    CHUNKS {
        bigserial id PK
        uuid doc_id FK
        int chunk_index
        text content
        vector embedding
        text doc_title
        text category
        text provider
        timestamptz created_at
    }

    CHAT_SESSIONS {
        uuid id PK
        text user_id
        text title
        timestamptz created_at
    }

    CHAT_MESSAGES {
        bigserial id PK
        uuid session_id FK
        text role
        text content
        jsonb sources
        int latency_ms
        timestamptz created_at
    }

    LLM_CALLS {
        bigserial id PK
        uuid request_id
        uuid session_id
        text user_id
        text route
        text provider
        text model
        text status
        text fallback_from
        int latency_ms
        int prompt_tokens
        int output_tokens
        numeric cost_usd
        boolean is_synthetic
        timestamptz created_at
    }

    FEEDBACK {
        bigserial id PK
        uuid request_id
        uuid session_id
        text user_id
        smallint rating
        text comment
        timestamptz created_at
    }

    DOCUMENTS ||--o{ CHUNKS : "découpé en"
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : "contient"
    CHAT_MESSAGES }o--o| FEEDBACK : "évalué par"
```

**Points importants**

- `chunks.embedding vector(1024)` : dimension imposée par `mxbai-embed-large`.
- `chunks.provider` : permet d'ignorer les vecteurs d'un autre fournisseur et de déclencher
  la réindexation.
- `UNIQUE (doc_id, chunk_index)` : un ré-import remplace proprement l'ancien découpage.
- `llm_calls` ne contient **aucun prompt** : seulement des métriques.
- `feedback.rating` contraint à `-1` ou `1` (pas de note neutre).
- Index HNSW cosinus sur `embedding`, index B-tree sur `doc_id`, `provider`, `created_at`.

```mermaid
flowchart LR
    Q["Vecteur requête"] --> H["Index HNSW<br/>cosinus"]
    H --> C1["chunk 1"]
    H --> C2["chunk 2"]
    H --> C3["chunk n"]
    C1 & C2 & C3 --> S["Scores<br/>1 - distance"]
    S --> F["Filtre MIN_SCORE"]
    F --> R["Rerank"]
```

---

## 7. `smartdesk_dw` — entrepôt

```mermaid
erDiagram
    STG_LLM_CALLS {
        date report_date
        text provider
        text model
        text status
        int prompt_tokens
        int output_tokens
        numeric cost_usd
        int latency_ms
    }

    STG_FEEDBACK {
        date report_date
        smallint rating
        uuid session_id
    }

    STG_TICKETS {
        uuid id
        varchar reference
        varchar status
        varchar category
        varchar priority
        timestamptz created_at
        timestamptz resolved_at
    }

    MART_ROI_DAILY {
        date report_date
        int total_calls
        int successful_calls
        bigint total_tokens
        numeric total_cost_usd
        numeric avg_latency_ms
        int positive_feedback
        int negative_feedback
        numeric estimated_net_value
    }

    STG_LLM_CALLS --> MART_ROI_DAILY : agrège
    STG_FEEDBACK --> MART_ROI_DAILY : agrège
    STG_TICKETS --> MART_ROI_DAILY : contexte tickets
```

### Lineage dbt

```mermaid
flowchart LR
    subgraph Sources["Sources"]
        S1["ai_db.llm_calls"]
        S2["ai_db.feedback"]
        S3["ticket_db.tickets<br/>via dblink"]
    end

    subgraph Staging["staging (vues)"]
        ST1["stg_llm_calls"]
        ST2["stg_feedback"]
        ST3["stg_tickets"]
    end

    subgraph Marts["marts (tables)"]
        M1["mart_roi_daily"]
    end

    S1 --> ST1 --> M1
    S2 --> ST2 --> M1
    S3 --> ST3 --> M1
    M1 --> TEST["assert_positive_roi"]
```

Deux niveaux de lecture du ROI :

| Source | Fraîcheur | Usage |
|---|---|---|
| `v_roi_daily` (ai_db) | Temps réel | Dashboard, API `/api/ai/roi/*` |
| `mart_roi_daily` (DW) | Batch dbt | Analyse historique, Metabase |

Formules documentées dans l'[ADR 0004](../docs/adr/0004-entrepot-postgres-dbt.md), avec
leurs limites : déflexion non causale, pas de groupe témoin.

---

## 8. Migrations et évolution

### Java — Flyway

- Un dossier `db/migration` par service.
- Versionné (`V1__...sql`), checksums vérifiés au démarrage.
- Une migration déjà appliquée ne doit jamais être modifiée.

### Python — migrations maison

`ai-service/app/db.py` :

```mermaid
flowchart TD
    A["Démarrage FastAPI"] --> B["Lecture app/migrations/V*.sql"]
    B --> C["Table schema_history<br/>version + checksum"]
    C --> D{"Déjà appliquée ?"}
    D -->|"oui, checksum identique"| E["Ignorée"]
    D -->|"oui, checksum différent"| F["Avertissement / erreur"]
    D -->|"non"| G["Exécution transactionnelle"]
    G --> H["INSERT historique"]
```

- `V1__base_schema.sql` : documents, chunks, conversations.
- `V2__llm_governance.sql` : `llm_calls`, `feedback`, `is_synthetic`.
- `V3__roi_daily_view.sql` : vue `v_roi_daily` (DROP + CREATE pour absorber les
  changements de colonnes).

---

## 9. Gouvernance des données

| Règle | Application |
|---|---|
| **Pas de prompt stocké** | `llm_calls` ne contient que tokens/coût/latence |
| **Pas de secret en base** | Clés LLM en variables d'environnement |
| **Données synthétiques identifiées** | `is_synthetic = true`, exclues du ROI |
| **Pas de données personnelles réelles en entraînement** | Jeux synthétiques + 49 phrases manuelles |
| **Purge RGPD** | `scripts/rgpd_purge.py` (simulation puis `--apply`) |
| **Suppression documentaire coordonnée** | fichier + `kb_db` + `ai_db` |
| **Rétention** | Conversations et feedback purgés selon la politique RGPD |

## 10. Sauvegarde et restauration

```bash
# Sauvegarde logique de toutes les bases
bash scripts/backup_db.sh

# Restauration
bash scripts/restore_db.sh <fichier>
```

Les volumes Docker à sauvegarder : `pgdata`, `kb-storage`, `attachments-data`,
`kafka-data`, `metabase-data`. Un `pg_dump` couvre les données ; les volumes couvrent
les fichiers binaires.
