# 03 — Workflows complets

Chaque workflow décrit **le déclencheur, les étapes, les sorties et les modes d'échec**.
Les diagrammes sont volontairement au niveau « service » : ils se lisent sans ouvrir le
code, mais chaque étape correspond à une fonction réelle.

---

## W1 — Authentification et session

**Déclencheur** : un utilisateur ouvre le frontend et saisit ses identifiants.

```mermaid
flowchart TD
    A["Saisie email + mot de passe"] --> B["POST /api/auth/login<br/>via gateway"]
    B --> C{"Compte actif ?"}
    C -->|"non"| D["403 Compte désactivé"]
    C -->|"oui"| E["BCrypt.matches"]
    E -->|"échec"| F["401 Identifiants invalides"]
    E -->|"succès"| G["JwtService.generate<br/>HS256 · 24 h"]
    G --> H["Réponse token + profil"]
    H --> I["Frontend stocke le token"]
    I --> J["GET /api/auth/me"]
    J --> K["Dashboard"]
```

| Élément | Détail |
|---|---|
| Entrée | `{ email, password }` |
| Sortie | `{ token, user }` |
| Sécurité | BCrypt, JWT signé HS256, expiration 24 h |
| Erreurs | 400 (validation), 401 (identifiants), 403 (compte inactif) |
| Reprise | Le frontend redirige vers `/login` sur 401 |

---

## W2 — Cycle de vie d'un ticket

**Déclencheur** : création manuelle, depuis l'assistant, ou par l'agent IA.

```mermaid
stateDiagram-v2
    [*] --> OPEN : création
    OPEN --> IN_PROGRESS : prise en charge / affectation
    OPEN --> CLOSED : clôture directe par le collaborateur
    IN_PROGRESS --> RESOLVED : note de résolution
    IN_PROGRESS --> CLOSED : clôture sans résolution
    RESOLVED --> IN_PROGRESS : réouverture
    RESOLVED --> CLOSED : confirmation
    CLOSED --> [*]
```

```mermaid
flowchart TD
    A["POST /api/tickets"] --> B["Validation du corps<br/>titre, description, enums"]
    B -->|"invalide"| C["400 — enum ou champ invalide"]
    B -->|"valide"| D["Génération de la référence<br/>TCK-XXXXXX"]
    D --> E["Persistance ticket_db"]
    E --> F["AuditRecorder"]
    E --> G["AiClient.suggest<br/>non bloquant"]
    E --> H["Notification<br/>création"]
    F --> I["Kafka ticket-events"]
    H --> J{"Kafka actif ?"}
    J -->|"oui"| I
    J -->|"non"| K["HTTP interne + INTERNAL_TOKEN"]
    I --> L["notification-service<br/>idempotent par eventId"]
    K --> L
    G --> M["Suggestion stockée<br/>sur le ticket"]
    L --> N["201 Created + ticket"]
```

| Règle métier | Comportement |
|---|---|
| Collaborateur | Voit et clôture uniquement ses tickets |
| Agent / Admin | Voient tout, affectent, changent statut et priorité |
| Suppression | Réservée à l'administrateur |
| Commentaires | Auteur ou support ; modifiables par leur auteur |
| Pièces jointes | 10 Mo, types contrôlés, accès propriétaire + support |
| IA en panne | Le ticket est créé, sans suggestion |

---

## W3 — Classification ML à la création

**Déclencheur** : l'utilisateur clique « Suggérer la catégorie (IA) ».

```mermaid
flowchart TD
    A["Titre + description"] --> B["POST /api/ai/classify"]
    B --> C["Chargement champion.joblib"]
    C -->|"absent"| D["503 — pas de modèle"]
    C -->|"présent"| E["TF-IDF 1-2 g"]
    E --> F["LogisticRegression calibrée"]
    F --> G["predict_proba"]
    G --> H{"Confiance ≥ 0,60 ?"}
    H -->|"oui"| I["Catégorie proposée"]
    H -->|"non"| J["OTHER — abstention"]
    I --> K["requires_human_validation = true"]
    J --> K
    K --> L["L'utilisateur confirme ou corrige"]
```

- La prédiction n'est **jamais appliquée automatiquement**.
- L'abstention évite un faux positif silencieux : mieux vaut `OTHER` qu'une mauvaise
  catégorie.
- Le seuil vient de `models/champion.json` (`abstention_threshold`), pas d'une constante
  cachée.

---

## W4 — Ingestion documentaire

**Déclencheur** : un agent importe un PDF, DOCX, TXT, MD ou HTML.

```mermaid
flowchart TD
    A["POST /api/kb/documents<br/>multipart"] --> B{"Rôle AGENT/ADMIN ?"}
    B -->|"non"| C["403"]
    B -->|"oui"| D["Contrôle taille + type"]
    D -->|"invalide"| E["400"]
    D -->|"valide"| F["Stockage fichier<br/>kb-storage"]
    F --> G["DocumentItem<br/>status = PROCESSING"]
    G --> H["POST /api/ai/ingest"]
    H --> I["Extraction texte<br/>PDF · DOCX · HTML · TXT"]
    I --> J["Chunking ~700 caractères<br/>chevauchement 1 phrase"]
    J --> K["Embeddings par lots de 32"]
    K --> L["INSERT documents + chunks<br/>vector(1024)"]
    L --> M["Index HNSW cosinus"]
    M --> N["status = INDEXED<br/>chunkCount"]
    N --> O["Invalidation cache Redis"]
    H -->|"échec"| P["status = FAILED<br/>errorMessage"]
```

| Étape | Détail | Pourquoi |
|---|---|---|
| Extraction | `pypdf`, `python-docx`, `HTMLParser` | Couvrir les formats internes réels |
| Découpage | ~700 caractères, 1 phrase de recouvrement | Assez petit pour être précis, assez grand pour garder le contexte |
| Embeddings | `mxbai-embed-large` (1024 dim) | Bon compromis français/anglais, local |
| Stockage | `chunks.embedding vector(1024)` | Recherche cosinus native |
| Index | HNSW cosinus | Recherche approximative rapide |
| Réindexation | Upsert par `doc_id` | Un ré-import remplace l'ancien contenu |

---

## W5 — Question RAG (stratégie advanced)

**Déclencheur** : l'utilisateur pose une question dans l'assistant.

```mermaid
flowchart TD
    A["Question brute"] --> B{"Stratégie ?"}
    B -->|"baseline"| C["Embedding de la question"]
    B -->|"advanced"| D["Réécriture LLM<br/>+ expansions métier"]
    D -->|"LLM indisponible"| E["Réécriture heuristique"]
    D --> F["Question reformulée"]
    E --> F
    F --> G["Recherche vectorielle<br/>question reformulée"]
    C --> H["Recherche vectorielle<br/>top_k × 4"]
    G --> I["Recherche sur la question brute<br/>fusion sans doublon"]
    H --> J["Candidats"]
    I --> J
    J --> K["Rerank hybride<br/>0,55 vecteur + 0,30 BM25 + 0,15 titre"]
    K --> L["Top 5"]
    L --> M{"Au moins un hit ?"}
    M -->|"non"| N["Réponse « je n'ai pas trouvé »<br/>+ invitation à créer un ticket"]
    M -->|"oui"| O["Contexte [S1]…[S5]"]
    O --> P["Prompt strict : répondre uniquement<br/>à partir du contexte"]
    P --> Q["LLM"]
    Q -->|"panne"| R["Extrait le plus pertinent<br/>+ avertissement"]
    Q -->|"ok"| S["Réponse + citations"]
    R --> T["Sources + latence + provider"]
    S --> T
    T --> U["Persistance chat_messages<br/>+ llm_calls"]
```

**Points de contrôle**

- La réécriture ne remplace jamais la question brute : les deux recherches sont fusionnées.
- Le rerank filtre les scores vectoriels inférieurs à `MIN_SCORE` (0,15).
- Si la réponse ne contient aucun `[S1]`, le service ajoute automatiquement la liste des
  sources.
- Le prompt et la réponse sont journalisés **sans le prompt complet** dans `llm_calls`
  (seuls tokens/coût/latence).

---

## W6 — Agent conversationnel avec outil

**Déclencheur** : « Crée un ticket pour mon écran cassé. »

```mermaid
flowchart TD
    A["POST /api/ai/agent/chat"] --> B["Prompt système<br/>+ message utilisateur"]
    B --> C["LLM avec tools"]
    C --> D{"Appel d'outil ?"}
    D -->|"non"| E["Réponse directe"]
    D -->|"oui"| F["Normalisation de l'appel<br/>natif ou textuel"]
    F --> G{"Outil connu ?"}
    G -->|"non"| H["Résultat d'erreur"]
    G -->|"oui"| I["create_ticket(title, description,<br/>priority, category)"]
    I --> J["POST /api/tickets<br/>identité technique AGENT"]
    J --> K{"2xx ?"}
    K -->|"oui"| L["Référence réelle<br/>TCK-XXXXXX"]
    K -->|"non"| M["Message d'échec déterministe"]
    L --> N["Résultat renvoyé au LLM"]
    M --> N
    N --> O["Reformulation"]
    O --> P["Réponse finale + actions"]
    H --> P
    E --> P
```

**Garde-fous**

- Boucle bornée à 3 tours d'outils.
- Si le modèle répète l'appel au lieu de conclure, la réponse utilise le résultat réel.
- Un échec d'outil n'est jamais présenté comme un succès.
- Aucune référence de ticket n'est inventée : elle vient de la réponse HTTP.

---

## W7 — Notifications (Kafka + repli HTTP)

```mermaid
flowchart LR
    A["Événement ticket<br/>créé / affecté / résolu"] --> B{"KAFKA_ENABLED ?"}
    B -->|"oui"| C["Publication ticket-events"]
    C --> D["notification-service<br/>@KafkaListener"]
    D --> E{"eventId déjà présent ?"}
    E -->|"oui"| F["Ignoré — idempotence"]
    E -->|"non"| G["INSERT notification"]
    B -->|"non"| H["POST /api/notifications/internal"]
    H --> I["Vérification INTERNAL_TOKEN"]
    I --> G
    G --> J["GET /api/notifications<br/>unread-count"]
    J --> K["Cloche + page notifications"]
```

| Garantie | Mise en œuvre |
|---|---|
| Au moins une fois | Kafka + accusés de traitement |
| Pas de doublon | `notification.id = event.eventId` |
| Repli | HTTP synchrone si Kafka désactivé |
| Cloisonnement | Un utilisateur ne lit que ses notifications |

---

## W8 — FinOps et ROI

```mermaid
flowchart TD
    A["Appel LLM"] --> B["record_call()"]
    B --> C["Estimation coût<br/>tokens × prix du modèle"]
    C --> D["INSERT llm_calls<br/>provider, model, latence, tokens, cost_usd"]
    B --> E["Métriques Prometheus<br/>llm_cost_usd_total, llm_tokens_total"]
    D --> F["Vue v_roi_daily<br/>ai_db — temps réel"]
    D --> G["dbt staging stg_llm_calls"]
    G --> H["mart_roi_daily<br/>smartdesk_dw — historique"]
    F --> I["GET /api/ai/roi/summary"]
    F --> J["GET /api/ai/roi/daily"]
    I --> K["Dashboard ROI"]
    J --> K
    H --> L["Metabase / analyse"]
```

**Formules assumées (ADR 0004)**

- `deflected_est = max(feedback_positifs − tickets_résolus, 0)` → approximation.
- `hours_saved = deflected_est × handle_minutes / 60`.
- `net_value = hours_saved × taux_horaire − coût_LLM`.
- Limites : déflexion non causale, échantillon faible, pas de groupe témoin.

---

## W9 — Cycle MLOps

```mermaid
flowchart TD
    A["train_synthetic.csv<br/>1 500 exemples"] --> B["Split stratifié 80/20"]
    B --> C["TF-IDF + LogReg"]
    C --> D["Calibration sigmoïde 5-fold"]
    D --> E["Évaluation synthétique<br/>F1 = 1,000"]
    A --> F["eval_manual.csv<br/>49 exemples réels"]
    D --> F
    F --> G["F1 réel = 0,702<br/>7 abstentions"]
    E --> H["champion.json + joblib"]
    G --> H
    H --> I["MLflow file:./mlruns<br/>params, métriques, artefact"]
    H --> J{"F1 réel ≥ champion + 0,02 ?"}
    J -->|"oui"| K["Promotion"]
    J -->|"non"| L["Refus — champion conservé"]
    K --> M["Service IA /api/ai/classify"]
    M --> N["Feedback réel"]
    N --> O["drift.py — PSI"]
    O -->|"PSI < 0,1"| P["stable"]
    O -->|"0,1 – 0,25"| Q["surveiller"]
    O -->|"≥ 0,25"| R["dérive → réentraîner"]
```

| Étape | Commande | Sortie |
|---|---|---|
| Entraîner | `python data-platform/ml/train.py` | `models/champion.joblib`, `champion.json` |
| Évaluer | `python scripts/eval_ml.py` | Code de sortie bloquant (seuil 0,65) |
| Dérive | `python data-platform/ml/drift.py` | `docs/models/drift.json` |
| Rapports | générés par `train.py` | `docs/models/*.md`, `comparison.json` |

---

## W10 — CI/CD

```mermaid
flowchart TD
    A["git push / pull request"] --> B["ci.yml"]
    B --> C["backend<br/>mvn verify + SBOM"]
    B --> D["ai-service<br/>compileall + pip-audit"]
    B --> E["frontend<br/>npm audit + build + SBOM"]
    B --> F["ml-eval<br/>F1 réel ≥ 0,65"]
    B --> G["rag-eval<br/>hit@5 ≥ 0,30"]
    B --> H["security<br/>Trivy + SARIF"]
    B --> I["manifests<br/>kubeconform"]

    A --> J["eval.yml"]
    J --> K["DeepEval<br/>seuil bloquant"]

    A -->|"push sur main"| L["images.yml"]
    L --> M["5 images Java"]
    L --> N["frontend"]
    L --> O["ai-service"]
    M & N & O --> P["GHCR :1.0.0 + :sha"]

    P --> Q["Kubernetes / ArgoCD"]
```

**Pourquoi les jobs sont indépendants** : un échec frontend ne doit pas masquer un échec
backend. Le verdict complet arrive en un seul passage.

---

## W11 — RGPD et purge

```mermaid
flowchart TD
    A["python scripts/rgpd_purge.py"] --> B{"--apply ?"}
    B -->|"non"| C["Simulation<br/>compte les lignes concernées"]
    B -->|"oui"| D["Purge des conversations<br/>et feedback anciens"]
    D --> E["Rapport de purge"]
    C --> E
    E --> F["Aucune donnée personnelle<br/>dans les jeux d'entraînement"]
```

- Les prompts ne sont pas stockés ; seuls les messages de conversation le sont, pour
  l'historique utilisateur.
- `is_synthetic = true` exclut les données de démonstration du ROI.
- Les documents importés restent la propriété de l'organisation.

---

## Récapitulatif

| Workflow | Déclencheur | Sortie principale | Échec maîtrisé |
|---|---|---|---|
| W1 Auth | Login | JWT | 401/403 explicites |
| W2 Tickets | Création | Ticket + événement | Création maintenue si IA HS |
| W3 Classif. | Suggestion | Catégorie ou `OTHER` | 503 si modèle absent |
| W4 Ingestion | Upload | Chunks vectorisés | Statut `FAILED` |
| W5 RAG | Question | Réponse citée | Extrait de repli |
| W6 Agent | Ordre | Ticket réel | Message d'échec déterministe |
| W7 Notifications | Événement | Notification | Repli HTTP |
| W8 FinOps | Appel LLM | Coût + ROI | Coût 0 si tokens absents |
| W9 MLOps | Réentraînement | Champion | Refus si pas de gain |
| W10 CI/CD | Push | Verdict + images | Job isolé |
| W11 RGPD | Purge | Rapport | Mode simulation |
