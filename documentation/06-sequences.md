# 06 — Diagrammes de séquences

Les séquences ci-dessous décrivent les **échanges réels** entre composants. Les noms de
routes et de services sont ceux du code.

---

## SQ-01 — Connexion et ouverture de session

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend React
    participant G as API Gateway
    participant A as auth-service
    participant DB as auth_db

    U->>F: Saisit email + mot de passe
    F->>G: POST /api/auth/login
    G->>A: POST /api/auth/login
    A->>DB: SELECT user WHERE email
    DB-->>A: Utilisateur + hash BCrypt
    A->>A: BCrypt.matches(password, hash)
    alt Identifiants valides
        A->>A: JwtService.generate(24 h)
        A-->>G: 200 token + profil
        G-->>F: 200 token + profil
        F->>F: Stockage du token
        F->>G: GET /api/auth/me (Bearer)
        G->>G: Vérifie HS256 et injecte X-User-*
        G->>A: GET /api/auth/me + en-têtes
        A-->>G: Profil
        G-->>F: Profil
        F-->>U: Dashboard
    else Mot de passe incorrect
        A-->>G: 401
        G-->>F: 401
        F-->>U: Message d'erreur
    end
```

---

## SQ-02 — Création d'un ticket et notification asynchrone

```mermaid
sequenceDiagram
    autonumber
    actor U as Collaborateur
    participant F as Frontend
    participant G as Gateway
    participant T as ticket-service
    participant DB as ticket_db
    participant K as Kafka
    participant N as notification-service
    participant ND as notification_db

    U->>F: Titre + description
    F->>G: POST /api/tickets
    G->>G: JWT → X-User-*
    G->>T: POST /api/tickets + identité
    T->>T: Validation + référence TCK-XXXXXX
    T->>DB: INSERT ticket
    T-->>G: 201 ticket
    G-->>F: 201 ticket
    F-->>U: Ticket affiché

    par Effets de bord
        T->>K: TicketEvent(eventId, type, userId)
        K->>N: ticket-events
        N->>ND: existsById(eventId) ?
        alt Événement nouveau
            N->>ND: INSERT notification
        else Déjà traité
            N->>N: Ignoré
        end
    and Suggestion IA
        T->>T: AiClient.suggest (non bloquant)
    end
```

---

## SQ-03 — Question RAG (réponse JSON)

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend
    participant G as Gateway
    participant AI as ai-assistant-service
    participant R as rag.py
    participant E as Embeddings
    participant PG as ai_db
    participant L as LLMGateway

    U->>F: Question
    F->>G: POST /api/ai/chat
    G->>AI: POST /api/ai/chat
    AI->>R: answer_question(message)
    R->>R: advanced_search()
    R->>L: rewrite(query) si advanced
    L-->>R: query reformulée
    R->>E: embed(query reformulée)
    E-->>R: vecteur 1024
    R->>PG: SELECT ... ORDER BY embedding <=> vecteur
    PG-->>R: candidats
    R->>PG: SELECT sur la question brute
    PG-->>R: candidats complémentaires
    R->>R: rerank hybride
    alt Au moins un hit
        R->>L: answer(question, contexte [S1..S5])
        L-->>R: réponse
    else Aucun hit
        R-->>R: NO_CONTEXT_ANSWER
    end
    R->>PG: INSERT chat_messages
    R->>PG: INSERT llm_calls (tokens, coût)
    R-->>AI: réponse + sources
    AI-->>G: 200 JSON
    G-->>F: 200 JSON
    F-->>U: Réponse citée
```

---

## SQ-04 — Streaming SSE de l'assistant

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend
    participant G as Gateway
    participant AI as FastAPI
    participant R as rag.py
    participant L as LLM

    U->>F: Question
    F->>G: POST /api/ai/chat/stream
    G->>AI: POST /api/ai/chat/stream
    AI->>R: stream_answer_question()
    R->>R: recherche + rerank
    R-->>AI: événement meta (sources)
    AI-->>F: event: meta
    F-->>U: Affiche les sources

    loop Pour chaque token
        R->>L: stream_answer()
        L-->>R: token
        R-->>AI: événement token
        AI-->>F: event: token
        F-->>U: Texte progressif
    end

    R->>R: persistance chat_messages + llm_calls
    R-->>AI: événement done
    AI-->>F: event: done
    F-->>U: Réponse complète + latence
```

**Contrat d'événements**

| Événement | Charge utile |
|---|---|
| `meta` | `session_id`, `sources`, `grounded`, `strategy`, `timings` |
| `token` | `text` |
| `done` | `answer`, `latency_ms`, `used_llm`, `provider`, `model` |
| `error` | `detail` |

---

## SQ-05 — Agent : function calling vers un ticket réel

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend
    participant AI as chat_agent.py
    participant L as Ollama
    participant TL as tools.py
    participant T as ticket-service
    participant DB as ticket_db

    U->>F: « Crée un ticket pour mon écran »
    F->>AI: POST /api/ai/agent/chat
    AI->>L: /api/chat + tools=[create_ticket]
    L-->>AI: tool_calls=[create_ticket(...)]
    AI->>AI: normalise les arguments
    AI->>TL: create_ticket(title, description, priority, category)
    TL->>T: POST /api/tickets + X-User-* techniques
    T->>DB: INSERT ticket
    DB-->>T: OK
    T-->>TL: 201 + référence
    TL-->>AI: « ticket TCK-XXXXXX créé »
    AI->>L: messages + résultat de l'outil
    L-->>AI: réponse finale
    AI-->>F: answer + action_taken + actions
    F-->>U: Confirmation avec la référence
```

**Cas particulier** : si le petit modèle renvoie l'appel en texte ou avec des arguments
malformés, `_text_tool_call` et `_malformed_text_call` récupèrent les champs connus. Si le
modèle répète l'appel, la réponse utilise le résultat réel sans créer un second ticket.

---

## SQ-06 — Ingestion d'un document

```mermaid
sequenceDiagram
    autonumber
    actor A as Agent
    participant F as Frontend
    participant G as Gateway
    participant KB as knowledge-base-service
    participant FS as Stockage
    participant DB as kb_db
    participant AI as ai-assistant-service
    participant PG as ai_db

    A->>F: Sélectionne un PDF
    F->>G: POST /api/kb/documents (multipart)
    G->>KB: POST /api/kb/documents
    KB->>KB: Contrôle rôle + type + taille
    KB->>FS: Écrit le fichier
    KB->>DB: INSERT document (PROCESSING)
    KB->>AI: POST /api/ai/ingest (fichier + doc_id)
    AI->>AI: extract_text()
    AI->>AI: chunk_text(700, overlap 1)
    AI->>AI: embed(chunks)
    AI->>PG: INSERT documents + chunks
    AI-->>KB: chunks + provider
    KB->>DB: UPDATE status=INDEXED, chunkCount
    KB->>KB: Invalidation cache
    KB-->>G: 201 document
    G-->>F: 201
    F-->>A: Document indexé
```

**En cas d'échec** : `status = FAILED`, `errorMessage` renseigné, aucun chunk partiel
n'est conservé (le `DELETE` par `doc_id` précède l'insertion).

---

## SQ-07 — Suggestion de catégorie

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend
    participant AI as ai-assistant-service
    participant M as champion.joblib

    U->>F: Titre + description
    F->>AI: POST /api/ai/classify
    AI->>M: Chargement du modèle
    M-->>AI: Pipeline TF-IDF + LogReg calibré
    AI->>AI: predict + predict_proba
    alt Confiance >= 0,60
        AI-->>F: catégorie + confidence
    else Confiance < 0,60
        AI-->>F: OTHER + abstained=true
    end
    F-->>U: Proposition à confirmer
```

---

## SQ-08 — Réinitialisation de mot de passe

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Frontend
    participant G as Gateway
    participant A as auth-service
    participant DB as auth_db
    participant M as SMTP

    U->>F: Email
    F->>G: POST /api/auth/password-reset/request
    G->>A: POST /api/auth/password-reset/request
    A->>DB: INSERT token (hash, expiration)
    alt MAIL_HOST configuré
        A->>M: Envoi du lien
        M-->>U: E-mail
    else Pas de SMTP
        A->>A: Jeton créé sans envoi
    end
    A-->>F: 202 (réponse générique)
    U->>F: Nouveau mot de passe + token
    F->>G: POST /api/auth/password-reset/confirm
    G->>A: POST /api/auth/password-reset/confirm
    A->>DB: Vérifie token + expiration
    A->>DB: UPDATE password_hash
    A-->>F: 204
    F-->>U: Connexion possible
```

---

## SQ-09 — Lecture du dashboard ROI

```mermaid
sequenceDiagram
    autonumber
    actor AD as Admin
    participant F as Frontend
    participant G as Gateway
    participant AI as ai-assistant-service
    participant PG as ai_db
    participant DW as smartdesk_dw

    AD->>F: Ouvre ROI & FinOps
    F->>G: GET /api/ai/roi/summary
    G->>AI: GET /api/ai/roi/summary
    AI->>PG: SELECT SUM(...) FROM v_roi_daily
    PG-->>AI: totaux
    AI->>AI: _champion_meta()
    AI-->>F: totaux + modèle
    F->>G: GET /api/ai/roi/daily?days=30
    G->>AI: GET /api/ai/roi/daily
    AI->>PG: SELECT * FROM v_roi_daily
    PG-->>AI: série
    AI-->>F: série quotidienne
    Note over F,DW: Le mart dbt mart_roi_daily sert<br/>l'historique analytique, pas le temps réel.
    F-->>AD: Graphiques + coûts + F1
```

---

## SQ-10 — Consommation idempotente d'un événement Kafka

```mermaid
sequenceDiagram
    autonumber
    participant T as ticket-service
    participant K as Kafka
    participant N as notification-service
    participant DB as notification_db

    T->>K: publish(TicketEvent eventId=E1)
    K->>N: deliver(E1)
    N->>DB: existsById(E1) ?
    alt Absent
        N->>DB: INSERT notification id=E1
        N-->>K: commit offset
    else Déjà présent (redélivrance)
        N->>N: ignore
        N-->>K: commit offset
    end
    K->>N: deliver(E1) à nouveau
    N->>DB: existsById(E1) = true
    N-->>K: commit sans doublon
```

**Pourquoi l'`eventId` est l'identifiant** : Kafka garantit « au moins une fois ». Utiliser
l'identifiant de l'événement comme clé primaire de la notification rend le consommateur
idempotent sans table de déduplication supplémentaire.

---

## Récapitulatif des participants

| Participant | Rôle dans les séquences |
|---|---|
| Frontend | Déclenche les appels, affiche l'état, consomme le SSE |
| API Gateway | Vérifie le JWT, propage l'identité, route |
| auth-service | Comptes, JWT, reset |
| ticket-service | Cycle de vie des tickets, audit, notifications |
| knowledge-base-service | Fichiers, métadonnées, orchestration d'ingestion |
| notification-service | Notifications idempotentes |
| ai-assistant-service | RAG, agent, classifieur, FinOps |
| PostgreSQL / pgvector | Persistance et recherche vectorielle |
| Kafka | Événements de ticket |
| Ollama / API LLM | Embeddings et génération |
