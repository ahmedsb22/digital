# 15 — Glossaire des notions

Ce glossaire explique **toutes les notions appliquées dans SmartDesk**, avec leur sens
général, leur usage précis dans le projet, et le fichier ou la commande qui les met en
œuvre. Il est organisé par domaine, puis complété par un index alphabétique.

```mermaid
flowchart TB
    subgraph Donnees["Données"]
        D1["OLTP"]
        D2["Entrepôt / OLAP"]
        D3["ETL / ELT"]
        D4["dbt"]
    end
    subgraph ML["Machine Learning"]
        M1["Features"]
        M2["Entraînement"]
        M3["Évaluation"]
        M4["Calibration"]
        M5["Dérive"]
    end
    subgraph IA["IA générative"]
        I1["LLM"]
        I2["Embedding"]
        I3["RAG"]
        I4["Agent / outil"]
        I5["Streaming"]
    end
    subgraph Produit["Produit"]
        P1["Microservices"]
        P2["API Gateway"]
        P3["JWT / RBAC"]
        P4["FinOps"]
        P5["MLOps"]
    end

    D1 --> D2 --> D4
    D2 --> M3
    M1 --> M2 --> M3 --> M5
    I2 --> I3 --> I1
    I4 --> I1
    I5 --> I1
    P4 --> I1
    P5 --> M2
```

---

## 1. Données

### Donnée

Information brute ou structurée. Dans SmartDesk : utilisateurs, tickets, documents,
chunks, appels LLM, feedback.

### OLTP — Online Transaction Processing

Système optimisé pour les transactions courtes et fréquentes (créer un ticket, lire un
profil). Les 5 bases applicatives sont OLTP.

### OLAP — Online Analytical Processing

Système optimisé pour les agrégations et l'analyse (coût par jour, tickets par catégorie).
L'entrepôt `smartdesk_dw` est OLAP.

### Entrepôt de données (data warehouse)

Base dédiée à l'analyse, alimentée par les sources opérationnelles. Ici :
`smartdesk_dw`, avec les schémas `staging` et `marts`.

### ETL / ELT

- **ETL** : Extraire, Transformer, Charger.
- **ELT** : Extraire, Charger, Transformer (la transformation se fait dans l'entrepôt).

dbt applique un modèle **ELT** : les données sont lues depuis `ai_db` et `ticket_db`,
puis transformées en SQL dans l'entrepôt.

### dbt (data build tool)

Outil qui transforme du SQL en modèles versionnés, testables et documentés. Dans
SmartDesk : `stg_llm_calls`, `stg_feedback`, `stg_tickets`, `mart_roi_daily`, plus le test
`assert_positive_roi`.

### Staging / Mart

- **Staging** : couche de nettoyage, une vue par source.
- **Mart** : table agrégée, prête pour l'analyse ou un dashboard.

### Lineage

Graphe des dépendances entre modèles : quelle table alimente quelle autre. Il permet de
savoir ce qui casse si une source change.

### Star schema

Organisation d'un entrepôt autour d'une table de faits (les mesures) et de dimensions
(les axes d'analyse). `mart_roi_daily` est une table de faits agrégée par date.

### Migration

Script versionné qui fait évoluer le schéma. Java : Flyway. Python : migrations maison
avec checksums.

### Idempotence

Propriété d'une opération qui peut être rejouée sans changer le résultat. Exemple :
consommer deux fois le même événement Kafka ne crée pas deux notifications.

### Rétention

Durée pendant laquelle une donnée est conservée. Les conversations et feedback sont
purgés via `scripts/rgpd_purge.py`.

---

## 2. Machine Learning

### Machine Learning (ML)

Programme qui apprend des régularités à partir de données, plutôt que de suivre des règles
écrites à la main. Ici : prédire la catégorie d'un ticket.

### Apprentissage supervisé

On fournit des exemples étiquetés (`texte → catégorie`) et le modèle apprend la
correspondance.

### Classification multi-classes

Prédire une classe parmi plusieurs. Ici 5 classes : `RESEAU`, `ACCES`, `MATERIEL`,
`LOGICIEL`, `EMAIL`.

### Feature

Variable d'entrée. Ici, les features sont les **n-grammes TF-IDF** du texte (mots seuls et
paires de mots).

### TF-IDF

*Term Frequency – Inverse Document Frequency*. Pondère un mot selon sa fréquence dans le
document et sa rareté dans le corpus. Un mot courant (« le ») pèse peu ; un mot
discriminant (« VPN ») pèse plus.

```text
tfidf(t, d) = tf(t, d) × log(N / df(t))
```

### N-gramme

Séquence de n mots. `(1, 2)` signifie : mots seuls + paires de mots. Cela capte
« mot de passe » ou « accès distant ».

### Régression logistique

Modèle linéaire qui estime la probabilité de chaque classe. Simple, rapide, interprétable :
chaque mot a un coefficient.

### Surapprentissage (overfitting)

Le modèle apprend par cœur les exemples d'entraînement et généralise mal. Le F1
synthétique de 1,000 est un signal de surapprentissage sur des templates.

### Jeu d'entraînement / de test

- Entraînement : le modèle apprend.
- Test : on mesure sur des exemples jamais vus.

Ici : split stratifié 80/20.

### Validation croisée (cross-validation)

On découpe les données en k blocs ; on entraîne k fois en laissant un bloc de côté. Cela
donne une estimation plus stable. Ici : 5-fold stratifié.

### Stratifié

Chaque pli conserve la proportion des classes. Indispensable quand les classes sont
déséquilibrées.

### Précision (precision)

Parmi les tickets prédits `RESEAU`, combien le sont vraiment ?

```text
precision = vrais positifs / (vrais positifs + faux positifs)
```

### Rappel (recall)

Parmi les vrais tickets `RESEAU`, combien ont été trouvés ?

```text
rappel = vrais positifs / (vrais positifs + faux négatifs)
```

### F1

Moyenne harmonique de la précision et du rappel. Le **F1 macro** moyenne le F1 de chaque
classe, ce qui donne le même poids à toutes les classes.

```text
F1 = 2 × (precision × rappel) / (precision + rappel)
```

### Matrice de confusion

Table qui croise prédictions et vérité. Elle montre quelles classes sont confondues.

### Calibration

Rendre les probabilités interprétables : une confiance de 0,8 doit correspondre à environ
80 % de réussite. `CalibratedClassifierCV(method="sigmoid")` apprend cette correction.

### Abstention

Le modèle refuse de répondre quand sa confiance est trop basse. Ici : seuil 0,60 →
`OTHER`. C'est une **validation humaine**, pas un échec.

### Seuil (threshold)

Valeur qui déclenche une décision. Le seuil d'abstention est stocké dans
`models/champion.json` pour être ajustable sans redéployer le code.

### Model card

Document qui décrit l'usage prévu, les données, les métriques, les limites et la
maintenance d'un modèle. Ici : `docs/models/model_card.md`.

### Datasheet

Fiche qui décrit l'origine, la taille et les biais d'un jeu de données. Ici :
`docs/data/datasheet.md`.

### Dérive (drift)

Changement de distribution des données entre l'entraînement et la production. Un modèle
entraîné sur un vocabulaire peut devenir moins pertinent si les utilisateurs changent de
formulation.

### PSI — Population Stability Index

Mesure de dérive entre deux distributions.

```text
PSI = Σ (q_i − p_i) × ln(q_i / p_i)
```

| PSI | Interprétation |
|---|---|
| < 0,1 | stable |
| 0,1 – 0,25 | à surveiller |
| ≥ 0,25 | dérive |

Ici : 0,0017 → stable.

### MLOps

Pratiques qui industrialisent le cycle de vie ML : données, entraînement, évaluation,
versionnement, déploiement, surveillance, réentraînement. Ici : `train.py`, `eval_ml.py`,
`drift.py`, MLflow, CI.

### MLflow

Outil de suivi d'expériences : paramètres, métriques, artefacts, modèles. Ici :
`MLFLOW_TRACKING_URI=file:./mlruns`, sans serveur.

### Champion / challenger

Le **champion** est le modèle en production ; le **challenger** est un candidat. On ne
promeut que si le challenger dépasse le champion d'une marge définie (+0,02 de F1 réel).

### Registre de modèles

Catalogue versionné des modèles. Ici, simplifié : `models/champion.json` + alias MLflow.

### Reproductibilité

Capacité à retrouver exactement le même résultat. Ici : seed 42, SHA-256 des datasets,
versions figées.

---

## 3. IA générative et RAG

### LLM — Large Language Model

Modèle entraîné à prédire le mot suivant sur d'énormes corpus. Il génère du texte, mais
ne « sait » pas ce qu'il n'a pas vu. D'où le RAG.

### Token

Unité de texte (mot, morceau de mot, ponctuation). Les coûts et les limites de contexte
se mesurent en tokens. `pricing.py` convertit les tokens en dollars.

### Fenêtre de contexte

Quantité maximale de tokens que le modèle peut lire en une fois. Le RAG sélectionne
seulement les passages utiles pour ne pas la saturer.

### Prompt

Instruction envoyée au modèle. Ici : un prompt système strict + le contexte `[S1]…[S5]`.

### Prompt système

Instruction qui cadre le comportement : « réponds uniquement à partir du contexte,
cite les sources, dis quand tu ne sais pas ».

### Hallucination

Réponse inventée, présentée comme vraie. Le RAG et les citations réduisent ce risque sans
l'éliminer totalement.

### Grounding

Ancrage de la réponse dans des sources vérifiables. Une réponse *grounded* cite un
document réel.

### Citation

Marqueur `[S1]`, `[S2]` qui renvoie à une source affichée. Ici, garanti par le prompt et
par `_ensure_citations()`.

### RAG — Retrieval-Augmented Generation

Architecture en deux temps : **retrouver** des passages pertinents, puis **générer** une
réponse à partir d'eux. Voir [09-ia-rag.md](09-ia-rag.md).

### Retrieval

Étape de recherche des passages candidats.

### Chunking

Découpage des documents en fragments. Ici : ~700 caractères, chevauchement d'une phrase.
Un chunk trop grand dilue l'information ; trop petit, il perd le contexte.

### Embedding

Vecteur de nombres qui représente le sens d'un texte. Deux textes proches sémantiquement
ont des vecteurs proches.

### Dimension

Taille du vecteur. Ici : 1024.

### Similarité cosinus

Mesure de l'angle entre deux vecteurs. 1 = identique, 0 = orthogonal.

```text
cos(a, b) = (a · b) / (||a|| × ||b||)
```

### Base vectorielle

Base optimisée pour rechercher les vecteurs les plus proches. Ici : pgvector, une
extension PostgreSQL.

### pgvector

Extension PostgreSQL qui ajoute le type `vector`, les opérateurs de distance et les index
HNSW/IVFFlat.

### HNSW

*Hierarchical Navigable Small World* : index approximatif en graphe, très rapide pour la
recherche des plus proches voisins. Compromis : rappel légèrement inférieur à une
recherche exacte.

### Top-k

Nombre de résultats conservés. Ici : `top_k = 5` fragments injectés dans le prompt.

### Hit@k

Proportion de questions dont le bon document apparaît dans les k premiers résultats.
Métrique de rappel.

### MRR — Mean Reciprocal Rank

Moyenne de l'inverse du rang du premier bon résultat.

```text
MRR = moyenne(1 / rang_du_premier_bon_résultat)
```

Un MRR de 1 signifie que le bon document est toujours premier.

### Précision@k

Proportion de résultats pertinents parmi les k premiers.

### Réécriture de requête (query rewriting)

Transformer une question mal formulée en requête plus proche du vocabulaire des documents.
Ici : LLM few-shot + expansions métier, avec repli heuristique.

### Recherche hybride

Combiner plusieurs signaux : similarité vectorielle, BM25, titre. Plus robuste qu'un seul
signal.

### BM25

Fonction de classement lexicale (variante de TF-IDF) qui tient compte de la longueur du
document et de la fréquence des termes. Excellente pour les sigles et noms exacts.

### Reranking

Réordonner les candidats après la recherche initiale, avec un signal plus coûteux mais
plus précis.

### Cross-encoder

Modèle qui lit la question **et** le passage ensemble pour produire un score. Plus précis
qu'un bi-encodeur, mais plus lent. Optionnel ici (RAM).

### Listwise

Le modèle reçoit tous les candidats et les classe ensemble, plutôt que de scorer chacun
séparément.

### Bi-encodeur

Modèle qui encode question et document séparément en vecteurs (c'est ce que fait
l'embedding). Rapide, utilisable à grande échelle.

### Repli (fallback)

Comportement de secours quand une dépendance échoue : extrait documentaire, `hash:1024`,
fournisseur LLM suivant.

### Repli d'embeddings `hash:1024`

Fournisseur déterministe qui transforme le texte en vecteur sans modèle. Il permet de
démarrer sans Ollama, avec une qualité de recherche dégradée. Les chunks sont réindexés
automatiquement quand le fournisseur change.

### Streaming (SSE)

Envoi progressif de la réponse via *Server-Sent Events*. Le client voit le texte apparaître
au lieu d'attendre la fin.

### SSE — Server-Sent Events

Protocole HTTP unidirectionnel serveur → client, adapté au streaming de texte.

### Agent

Système qui combine un LLM avec des **outils** et une boucle de décision : le modèle peut
choisir d'agir, observer le résultat, puis répondre.

### Function calling / tool calling

Capacité du LLM à produire un appel structuré (`create_ticket` avec des arguments) que le
code exécute réellement.

### Outil (tool)

Fonction exposée au modèle, avec un schéma JSON. Ici : `create_ticket` uniquement.

### Boucle d'agent

Cycle « le modèle décide → l'outil s'exécute → le résultat revient au modèle ». Bornée à
3 tours pour éviter les boucles infinies.

### Prompt injection

Tentative de faire ignorer les instructions du système par une entrée utilisateur. Les
outils fermés et l'absence d'exécution arbitraire limitent l'impact.

### Passerelle LLM

Couche qui uniformise plusieurs fournisseurs, gère les priorités, les capacités et les
pannes. Ici : `llm_gateway.py`.

### Disjoncteur (circuit breaker)

Après N échecs, on arrête d'appeler un service pendant un temps, pour ne pas aggraver la
panne. Trois états : fermé, ouvert, half-open.

### Half-open

État de test : on laisse passer une requête pour voir si le service est revenu.

### Rate limiting

Limitation du nombre de requêtes par client. Non implémenté ici (limite connue).

---

## 4. Architecture et sécurité

### Microservices

Découpage en services autonomes, chacun avec son domaine et sa base. Ici : 5 services
métier + 1 service IA.

### Database per service

Chaque service possède sa base ; aucun service ne lit directement celle d'un autre.

### API Gateway

Point d'entrée unique qui route, authentifie et applique les politiques transverses.

### Routage

Direction d'une requête vers le bon service selon le chemin.

### JWT — JSON Web Token

Jeton signé qui contient l'identité et les droits. Ici : HS256, 24 h.

### HS256

Signature HMAC avec un secret partagé. Simple, adapté à un émetteur et un vérificateur
uniques.

### Claim

Information contenue dans le jeton (`sub`, `email`, `role`…).

### RBAC — Role-Based Access Control

Autorisation fondée sur des rôles. Ici : `COLLABORATOR`, `AGENT`, `ADMIN`.

### BCrypt

Fonction de hachage de mot de passe, lente et salée, conçue pour résister aux attaques par
force brute.

### En-têtes de confiance (`X-User-*`)

En-têtes internes injectés par le gateway. Ils ne sont jamais acceptés depuis un client :
le gateway les supprime puis les réécrit.

### INTERNAL_TOKEN

Jeton partagé pour les appels internes (ticket → notification).

### IDOR

*Insecure Direct Object Reference* : accéder à la ressource d'un autre en changeant un
identifiant. Contré par la vérification de propriété.

### mTLS

TLS mutuel entre services. Non implémenté ici ; recommandé en production.

### CORS

Politique qui contrôle quelles origines peuvent appeler l'API depuis un navigateur.

### Secret

Valeur sensible (clé, mot de passe) fournie par l'environnement, jamais commitée.

### Rotation de secret

Remplacer un secret périodiquement. Changer `JWT_SECRET` invalide tous les jetons.

### SBOM

*Software Bill of Materials* : inventaire des dépendances et de leurs versions. Ici :
CycloneDX.

### CVE

Vulnérabilité publique identifiée. `pip-audit`, `npm audit` et Trivy les détectent.

### Trivy

Scanner de vulnérabilités de fichiers, d'images et de secrets.

### Chiffrement au repos / en transit

Protection des données stockées et des échanges. HTTPS en production ; disque chiffré côté
infrastructure.

### RGPD

Règlement européen sur les données personnelles : minimisation, finalité, droits d'accès
et d'effacement.

---

## 5. Exploitation et produit

### Observabilité

Capacité à comprendre l'état interne d'un système à partir de ses sorties : logs, métriques,
traces.

### Métrique

Mesure agrégée dans le temps (latence, nombre de requêtes, coût).

### Trace

Parcours d'une requête à travers plusieurs services, avec un `traceId` commun.

### Span

Segment d'une trace (un appel HTTP, une requête SQL).

### Prometheus

Base de métriques qui scrape des endpoints HTTP.

### Grafana

Outil de dashboards qui lit Prometheus et d'autres sources.

### Zipkin

Outil de collecte et de visualisation de traces distribuées.

### Healthcheck / readiness

- **Liveness** : le service est vivant.
- **Readiness** : le service est prêt à recevoir du trafic (DB + modèle).

### CI/CD

- **CI** : intégration continue (build, tests, audits).
- **CD** : livraison/déploiement continu (images, manifestes, ArgoCD).

### GitHub Actions

Plateforme d'exécution des workflows CI/CD. Ici : `ci.yml`, `eval.yml`, `images.yml`.

### GHCR

GitHub Container Registry : stockage des images Docker.

### Kustomize

Outil de composition de manifestes Kubernetes sans templates.

### ArgoCD

Outil GitOps qui synchronise un cluster avec l'état décrit dans Git.

### Docker Compose

Orchestrateur local de conteneurs, avec des profils pour activer des groupes de services.

### Profil Compose

Groupe de services activé à la demande (`core`, `data`, `observability`, `ollama`).

### FinOps

Pratique qui rend le coût du cloud/IA visible, attribuable et optimisable. Ici : coût par
appel LLM, tokens, dashboard ROI.

### ROI

*Return on Investment*. Ici : valeur estimée des tickets évités moins le coût LLM, avec
des formules explicitement approximatives.

### Déflexion

Tickets évités grâce à une réponse self-service. Mesurée indirectement par les feedbacks
positifs ; ce n'est pas une preuve causale.

### KPI

Indicateur clé de performance (hit@1, F1, MRR, coût, latence).

### SLO / SLA

Objectif de niveau de service / engagement contractuel. Non formalisés ici.

---

## 6. Index alphabétique

| Terme | Section |
|---|---|
| Abstention | ML |
| Agent | IA |
| API Gateway | Architecture |
| ArgoCD | Exploitation |
| BCrypt | Architecture |
| BM25 | IA |
| Calibration | ML |
| Champion / challenger | ML |
| Chunking | IA |
| CI/CD | Exploitation |
| Citation | IA |
| Classification | ML |
| CORS | Architecture |
| Cross-encoder | IA |
| CVE | Architecture |
| dbt | Données |
| Déflexion | Exploitation |
| Dérive | ML |
| Dimension | IA |
| Disjoncteur | IA |
| Docker Compose | Exploitation |
| Donnée | Données |
| ELT / ETL | Données |
| Embedding | IA |
| Entrepôt | Données |
| F1 | ML |
| Fallback | IA |
| Feature | ML |
| Fenêtre de contexte | IA |
| FinOps | Exploitation |
| Function calling | IA |
| GHCR | Exploitation |
| Grafana | Exploitation |
| Grounding | IA |
| Hallucination | IA |
| Half-open | IA |
| HNSW | IA |
| HS256 | Architecture |
| Idempotence | Données |
| IDOR | Architecture |
| INTERNAL_TOKEN | Architecture |
| JWT | Architecture |
| KPI | Exploitation |
| Kustomize | Exploitation |
| Lineage | Données |
| Listwise | IA |
| LLM | IA |
| Mart | Données |
| Matrice de confusion | ML |
| Métrique | Exploitation |
| Microservices | Architecture |
| Migration | Données |
| MLflow | ML |
| MLOps | ML |
| Model card | ML |
| MRR | IA |
| mTLS | Architecture |
| N-gramme | ML |
| Observabilité | Exploitation |
| OLAP / OLTP | Données |
| Outil | IA |
| Passerelle LLM | IA |
| pgvector | IA |
| Précision | ML |
| Précision@k | IA |
| Profil Compose | Exploitation |
| Prometheus | Exploitation |
| Prompt | IA |
| Prompt injection | IA |
| PSI | ML |
| Rappel | ML |
| RAG | IA |
| Rate limiting | IA |
| RBAC | Architecture |
| Recherche hybride | IA |
| Régression logistique | ML |
| Reranking | IA |
| Réécriture de requête | IA |
| Reproductibilité | ML |
| Retrieval | IA |
| RGPD | Architecture |
| ROI | Exploitation |
| Rotation de secret | Architecture |
| Routage | Architecture |
| SBOM | Architecture |
| Secret | Architecture |
| Seuil | ML |
| Similarité cosinus | IA |
| Span | Exploitation |
| SSE | IA |
| Star schema | Données |
| Staging | Données |
| Stratifié | ML |
| Streaming | IA |
| Surapprentissage | ML |
| TF-IDF | ML |
| Token | IA |
| Top-k | IA |
| Trace | Exploitation |
| Trivy | Architecture |
| Validation croisée | ML |
| Zipkin | Exploitation |
