# 09 — RAG : retrieval-augmented generation

## 1. Pourquoi le RAG

Un LLM seul ne connaît pas les procédures internes d'une entreprise. Deux mauvaises
solutions existent :

- **fine-tuning** : coûteux, à refaire à chaque document modifié, et ne cite pas ses
  sources ;
- **coller tout le corpus dans le prompt** : dépasse la fenêtre de contexte, coûte cher et
  noie l'information utile.

Le **RAG** (*Retrieval-Augmented Generation*) répond au bon endroit : on **récupère**
d'abord les passages pertinents, puis on **génère** une réponse à partir d'eux. Le modèle
reste généraliste ; la connaissance reste dans la base documentaire, mise à jour sans
réentraînement.

```mermaid
flowchart LR
    D["Documents internes"] --> I["Indexation"]
    I --> V[("Vecteurs + texte")]
    Q["Question"] --> R["Retrieval"]
    V --> R
    R --> C["Contexte pertinent"]
    C --> L["LLM"]
    Q --> L
    L --> A["Réponse citée"]
```

**Ce que le RAG apporte ici**

| Sans RAG | Avec SmartDesk |
|---|---|
| Réponse inventée | Réponse fondée sur un extrait réel |
| Aucune preuve | Citations `[S1]`, `[S2]` + sources |
| Corpus figé dans le modèle | Document ajouté = interrogeable immédiatement |
| Coût par appel imprévisible | Contexte borné à 5 fragments |

---

## 2. Le pipeline complet

```mermaid
flowchart TD
    A["Question brute"] --> B{"RAG_STRATEGY"}
    B -->|"baseline"| C["Embedding direct"]
    B -->|"advanced"| D["Réécriture de requête"]

    D --> E{"LLM disponible ?"}
    E -->|"oui"| F["LLM few-shot JSON<br/>+ expansions métier"]
    E -->|"non"| G["Réécriture heuristique"]
    F --> H["Requête reformulée"]
    G --> H

    C --> I["Recherche vectorielle<br/>top_k × 4"]
    H --> J["Recherche sur la requête reformulée"]
    J --> K["Recherche sur la question brute"]
    K --> L["Fusion sans doublon"]
    I --> M["Candidats"]
    L --> M

    M --> N["Rerank"]
    N --> O{"RAG_RERANK_MODE"}
    O -->|"hybrid"| P["BM25 + vecteur + titre"]
    O -->|"llm"| Q["Classement listwise LLM"]
    O -->|"cross_encoder"| R["Cross-encoder local"]

    P --> S["Top 5"]
    Q --> S
    R --> S
    S --> T{"Au moins un hit ?"}
    T -->|"non"| U["Réponse d'absence de contexte"]
    T -->|"oui"| V["Contexte [S1]…[S5]"]
    V --> W["Prompt strict"]
    W --> X["Génération"]
    X -->|"panne"| Y["Extrait le plus pertinent"]
    X -->|"ok"| Z["Réponse + sources"]
    Y --> Z
```

---

## 3. Ingestion et découpage

| Paramètre | Valeur | Raison |
|---|---|---|
| `CHUNK_SIZE` | 700 caractères | Compromis précision / contexte |
| `CHUNK_OVERLAP_SENTENCES` | 1 phrase | Évite de couper une idée à la frontière |
| `EMBEDDING_BATCH_SIZE` | 32 | Limite la mémoire et les appels Ollama |
| `EMBED_DIM` | 1024 | Dimension de `mxbai-embed-large` |
| Formats | PDF, DOCX, TXT, MD, HTML | Formats internes réels |
| Taille max | 20 Mo | Protection mémoire |

```mermaid
flowchart LR
    F["Fichier"] --> X["Extraction texte"]
    X --> N["Normalisation<br/>espaces, sauts de ligne"]
    N --> S["Découpage par sections"]
    S --> C["Fragments ~700 caractères<br/>+ 1 phrase de recouvrement"]
    C --> E["Embeddings par lots"]
    E --> DB[("documents + chunks")]
```

**Pourquoi le chevauchement** : une procédure contient souvent une condition dans une
phrase et l'action dans la suivante. Sans recouvrement, le fragment peut perdre le lien
entre les deux.

---

## 4. Embeddings et recherche vectorielle

- Modèle : **`mxbai-embed-large`** via Ollama, 1024 dimensions.
- Similarité : **cosinus**, calculée par pgvector (`<=>`).
- Index : **HNSW** (Hierarchical Navigable Small World), approximatif mais rapide.
- Repli : **`hash:1024`**, déterministe, sans sémantique — le service démarre et reste
  utilisable, avec une qualité de recherche lexicale.

```mermaid
flowchart TB
    Q["Question"] --> E["Embedding 1024 dims"]
    E --> SQL["SELECT ... ORDER BY embedding <=> q LIMIT k"]
    SQL --> IDX["Index HNSW"]
    IDX --> R["Résultats triés par similarité"]
```

**Point critique — cohérence des fournisseurs** : deux modèles différents produisent des
espaces vectoriels incomparables. `chunks.provider` enregistre le modèle utilisé ; si le
fournisseur actif change, `reindex_embeddings()` recalcule les vecteurs des chunks
existants. Sans cela, la recherche ne renverrait plus rien et l'assistant répondrait
systématiquement « je n'ai pas trouvé ».

---

## 5. Réécriture de requête (pre-retrieval)

Les utilisateurs écrivent « je bosse de la maison, rien ne marche », alors que la
procédure parle de « VPN », « authentification à deux facteurs » et « accès distant ».

La réécriture produit :

- une **requête reformulée** avec le vocabulaire métier ;
- des **expansions** (synonymes, sigles, produits) ;
- une **méthode** (`llm` ou `heuristic`) et une latence.

```mermaid
flowchart LR
    Q["« rien ne marche à la maison »"] --> R["Réécriture"]
    R --> Q2["« VPN accès distant<br/>authentification MFA<br/>connexion domicile »"]
    Q2 --> S["Recherche"]
```

**Repli heuristique** : si le LLM échoue, un ensemble de règles et de synonymes métier
produit une reformulation déterministe. Le service ne dépend donc pas du LLM pour
retrouver un document.

**Sécurité de rappel** : la recherche est faite sur la requête reformulée **et** sur la
question brute, puis fusionnée. Une mauvaise réécriture ne peut pas faire perdre un
document que la question brute aurait trouvé.

---

## 6. Reranking (post-retrieval)

Trois modes, sélectionnés par `RAG_RERANK_MODE`.

### 6.1 Hybride (défaut)

```text
score_final = 0,55 × vecteur_normalisé
            + 0,30 × BM25_normalisé
            + 0,15 × couverture du titre
```

| Composante | Ce qu'elle apporte |
|---|---|
| Vecteur | Proximité sémantique |
| BM25 | Correspondance lexicale exacte (sigles, noms de produits) |
| Titre | Pénalise les fragments hors sujet |

Coût : ~4 ms, aucun appel LLM, entièrement déterministe.

### 6.2 LLM listwise

Le modèle reçoit les 10 meilleurs candidats et renvoie un classement JSON. Plus précis
sur les formulations ambiguës, mais coûteux (5–7 s sur CPU). Repli lexical si le LLM
échoue ou renvoie un classement invalide.

### 6.3 Cross-encoder (option)

`ms-marco-MiniLM-L-6-v2` chargé à la demande. Meilleur en précision, mais ~90 Mo à 2 Go de
RAM et un modèle surtout anglophone. Repli hybride automatique en cas d'échec mémoire.

```mermaid
flowchart LR
    C["Candidats"] --> H{"Mode"}
    H -->|"hybrid"| H1["BM25 + vecteur + titre"]
    H -->|"llm"| H2["Classement JSON"]
    H -->|"cross_encoder"| H3["Cross-encoder"]
    H1 --> T["Top 5"]
    H2 -->|"échec"| H1
    H3 -->|"échec"| H1
    H2 --> T
    H3 --> T
```

---

## 7. Génération et citations

Le prompt système impose :

1. répondre **uniquement** à partir du contexte fourni ;
2. citer les sources avec `[S1]`, `[S2]`… ;
3. dire explicitement quand l'information est absente ;
4. répondre en français, de façon concise.

```text
[S1] Document : Procédure VPN (catégorie RESEAU, section 2)
Pour se connecter au VPN, ouvrir le client, saisir …
```

**Garantie de citation** : si le modèle oublie les marqueurs, `_ensure_citations()` ajoute
la liste des sources. Une réponse sourcée ne peut donc pas être affichée sans preuve.

**Extrait de repli** : si tous les fournisseurs LLM échouent, le service renvoie le
meilleur fragment avec un avertissement explicite, plutôt qu'une erreur 500.

---

## 8. Streaming

`POST /api/ai/chat/stream` émet des **Server-Sent Events** :

| Événement | Contenu |
|---|---|
| `meta` | sources, session, stratégie, timings |
| `token` | fragment de texte |
| `done` | réponse complète, latence, provider, `used_llm` |
| `error` | détail |

Le frontend lit le flux avec `ReadableStream` et affiche la réponse au fil de l'eau.
`POST /api/ai/chat` reste disponible pour les clients non-streaming.

---

## 9. Passerelle LLM

Le service ne parle jamais directement à un fournisseur : il passe par `LLMGateway`.

```mermaid
flowchart TD
    R["Rôle : default / tools / rewrite / rerank"] --> C["Candidats triés par priorité"]
    C --> B{"Disjoncteur ouvert ?"}
    B -->|"oui"| N["Fournisseur suivant"]
    B -->|"non"| P["Appel"]
    P -->|"succès"| OK["Completion"]
    P -->|"429 / 402 / 5xx / timeout"| F["Échec retentable"]
    F --> N
    P -->|"400 / 401 / 403 / 404"| STOP["LLMUnavailable<br/>erreur de configuration"]
    N --> ALL{"Tous épuisés ?"}
    ALL -->|"oui"| U["LLMUnavailable"]
    ALL -->|"non"| C
```

| Fournisseur | Type | Rôle | Remarque |
|---|---|---|---|
| Groq | OpenAI-compatible | génération rapide | offre gratuite, priorité haute |
| DeepInfra | OpenAI-compatible | repli | solde requis pour inférer |
| Ollama | local | embeddings + repli | aucune clé, données locales |

- **Clé côté serveur uniquement** : `api_key_env`, jamais dans le frontend.
- **Disjoncteur par fournisseur** : 3 échecs → ouvert 30 s → half-open.
- **Capacités** : `supports_tools`, `supports_json`, `supports_stream` filtrent les
  candidats selon le rôle.

---

## 10. Évaluation

### 10.1 Retrieval — `scripts/eval_rag.py`

15 questions : 7 faciles, 8 paraphrases difficiles. `top_k = 5`.

| Jeu | Stratégie | hit@1 | hit@5 | MRR | précision@5 |
|---|---|---|---|---|---|
| Facile | baseline | 100 % | 100 % | 1,000 | 0,829 |
| Facile | advanced | 100 % | 100 % | 1,000 | 0,886 |
| Difficile | baseline | 38 % | 88 % | 0,625 | 0,450 |
| Difficile | advanced | **88 %** | **100 %** | **0,906** | **0,625** |

**Lecture honnête** : le gain est massif sur les paraphrases (+50 pts de hit@1), mais la
précision@5 reste limitée (0,625) parce que plusieurs fragments voisins du même document
sont pertinents. Le rappel est excellent (100 % hit@5), le classement perfectible.

### 10.2 Génération — DeepEval

| Niveau | Métriques | Résultat |
|---|---|---|
| Déterministe | `PatternMatchMetric` : citation `[S1]`, longueur ≥ 80, mot-clé métier | 15/15, 100 % citations, 100 % mots-clés |
| Juge LLM (option) | `Faithfulness`, `AnswerRelevancy`, `ContextualRelevancy` | branché, non exécuté sur la machine 4 Go |

Le juge LLM est optionnel : les seuils déterministes restent bloquants en CI, et l'absence
de juge ne fait pas échouer la build.

### 10.3 Requêtes de vérification

```bash
.venv/Scripts/python scripts/eval_rag.py --compare
.venv/Scripts/python scripts/eval_deepeval.py --no-judge
```

---

## 11. Limites et pistes

| Limite | Cause | Piste |
|---|---|---|
| Précision@5 = 0,625 | Fragments voisins d'un même document | Déduplication par document, cross-encoder |
| Latence advanced 5–7 s | Réécriture LLM sur CPU | Cache de réécriture, modèle plus petit |
| Français uniquement | Modèle d'embedding et prompts | Modèle multilingue |
| Pas de recherche web | Périmètre | Ajouter Tavily/Brave comme source |
| Réponses parfois trop longues | Prompt | Contrainte de longueur explicite |
| Pas de rerank cross-encoder par défaut | RAM 4 Go | Activer `RAG_RERANK_MODE=cross_encoder` sur machine ≥ 8 Go |

## 12. Configuration

| Variable | Défaut | Effet |
|---|---|---|
| `RAG_STRATEGY` | `advanced` | `baseline` ou `advanced` |
| `RAG_QUERY_REWRITE` | `true` | Active la réécriture |
| `RAG_RERANK` | `true` | Active le rerank |
| `RAG_RERANK_MODE` | `hybrid` | `hybrid`, `llm`, `cross_encoder` |
| `RERANK_CANDIDATES` | `10` | Candidats envoyés au LLM |
| `TOP_K` | `5` | Fragments injectés |
| `MIN_SCORE` | `0,15` | Seuil de similarité minimal |
| `REWRITE_MODEL` / `RERANK_MODEL` | modèle courant | Modèles dédiés |
| `EMBED_MODEL` | `mxbai-embed-large` | Modèle d'embedding |
| `LLM_PROVIDER` | `auto` | `auto`, `api`, `ollama` |

## 13. Ce qu'il faut retenir

Le RAG de SmartDesk est **avancé mais mesuré** : réécriture, hybridation, rerank et
citations sont réels, mais chaque ajout a un coût explicite et un repli. La comparaison
baseline/advanced est reproductible, et les limites (précision@5, latence) sont publiées
avec les résultats. C'est ce qui distingue une démonstration d'un système évalué.
