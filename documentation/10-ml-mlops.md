# 10 — Machine Learning et MLOps

## 1. Le problème posé

À la création d'un ticket, l'utilisateur choisit une catégorie parmi six. En pratique, il
se trompe ou laisse `OTHER`. Un classifieur peut **pré-remplir** la catégorie — à
condition de ne pas se tromper silencieusement.

C'est un problème de **classification de texte multi-classes** :

- entrée : `titre + description` en français ;
- sortie : `RESEAU`, `ACCES`, `MATERIEL`, `LOGICIEL`, `EMAIL` ;
- sixième sortie possible : `OTHER`, produite par **abstention**, pas par apprentissage.

**Contrainte forte** : la suggestion est **toujours validée par un humain**. Le modèle
assiste, il ne décide pas.

---

## 2. Données

| Jeu | Origine | Taille | `is_synthetic` | Usage |
|---|---|---|---|---|
| `train_synthetic.csv` | générateur déterministe (seed 42) | 1 500 | `true` | Entraînement |
| `eval_manual.csv` | rédigé à la main | 49 | `false` | Évaluation, promotion |
| `llm_calls`, `feedback` | production | variable | `false` | ROI, FinOps |

```mermaid
flowchart LR
    G["Générateur seed 42"] --> S["1 500 exemples<br/>5 classes équilibrées"]
    H["Rédaction manuelle"] --> R["49 exemples<br/>phrases variées, bruit"]
    S --> T["Entraînement + CV"]
    R --> E["Évaluation honnête"]
    T --> M["champion.joblib"]
    E --> M
```

**Biais connus, documentés**

- Le synthétique est **templatisé** : il partage le vocabulaire du générateur, d'où un F1
  artificiellement parfait.
- Les 5 classes sont équilibrées artificiellement.
- Français uniquement, aucune donnée personnelle réelle.
- Pas de détection de priorité ni d'urgence.

---

## 3. Pipeline d'entraînement

```mermaid
flowchart TD
    A["train_synthetic.csv"] --> B["Split stratifié<br/>80 % / 20 %"]
    B --> C["TF-IDF<br/>1-2 g · sublinear_tf"]
    C --> D["LogisticRegression<br/>class_weight=balanced"]
    D --> E["CalibratedClassifierCV<br/>sigmoïde · 5-fold"]
    E --> F["Modèle champion"]
    F --> G["Évaluation synthétique"]
    F --> H["Évaluation réelle<br/>49 exemples"]
    G --> I["Rapport + comparison.json"]
    H --> I
    F --> J["champion.joblib<br/>champion.json"]
    I --> K["MLflow<br/>params · métriques · artefact"]
```

### Pourquoi TF-IDF + régression logistique ?

| Critère | TF-IDF + LogReg | BERT / transformer |
|---|---|---|
| Interprétabilité | Coefficients par mot | Boîte noire |
| Temps d'entraînement | Secondes | Minutes/heures |
| RAM | Faible | 1–4 Go |
| Données nécessaires | Petites | Beaucoup |
| Calibration | Native via `CalibratedClassifierCV` | Souvent mal calibrée |
| Explicabilité en soutenance | Immédiate | Difficile |

Sur une machine à 4 Go et avec 1 500 exemples, le modèle simple est **le bon choix
d'ingénierie**, pas un compromis par paresse.

---

## 4. Calibration et abstention

### 4.1 Calibration

`LogisticRegression` produit des scores, pas des probabilités fiables.
`CalibratedClassifierCV(method="sigmoid", cv=5)` apprend une fonction de calibration : une
confiance de 0,7 signifie alors « environ 70 % de chances d'avoir raison ».

```mermaid
flowchart LR
    X["Texte"] --> V["TF-IDF"]
    V --> L["LogReg"]
    L --> P["Scores bruts"]
    P --> C["Calibration sigmoïde"]
    C --> Q["Probabilités fiables"]
    Q --> D{"max >= 0,60 ?"}
    D -->|"oui"| R["Catégorie"]
    D -->|"non"| O["OTHER"]
```

### 4.2 Abstention

```text
si max(proba) < 0,60  →  OTHER
sinon                 →  argmax(proba)
```

L'abstention transforme une erreur silencieuse en **demande de validation**. C'est
préférable pour un support : un ticket `OTHER` est trié par un humain, tandis qu'un
ticket mal classé part dans la mauvaise file et perd du temps.

Le seuil est stocké dans `models/champion.json` et lu par l'API — il n'est pas codé en dur.

---

## 5. Résultats

### 5.1 Synthétique (borne haute)

| Métrique | Valeur |
|---|---|
| Accuracy | 1,000 |
| F1 macro | 1,000 |
| F1 macro CV 5-fold | 1,000 ± 0,000 |

### 5.2 Réel (honnête)

| Classe | Précision | Rappel | F1 | Support |
|---|---|---|---|---|
| RESEAU | 0,667 | 0,600 | 0,632 | 10 |
| ACCES | 0,625 | 0,556 | 0,588 | 9 |
| MATERIEL | 0,800 | 0,800 | 0,800 | 10 |
| LOGICIEL | 0,750 | 0,600 | 0,667 | 10 |
| EMAIL | 1,000 | 0,700 | 0,824 | 10 |
| **Macro** | — | — | **0,702** | **49** |

- Accuracy réelle : **0,653**.
- Abstentions : **7 / 49**.
- Écart synthétique − réel : **+0,298**.

```mermaid
flowchart LR
    A["F1 synthétique 1,000"] --> C["Écart +0,298"]
    B["F1 réel 0,702"] --> C
    C --> D["Cause : templates<br/>vocabulaire partagé"]
    C --> E["Conséquence :<br/>le synthétique est une borne haute"]
    D --> F["Décision : seuil CI<br/>sur le F1 réel uniquement"]
    E --> F
```

**Lecture** : le F1 réel de 0,702 dépasse l'objectif de 0,70, mais l'écart de 30 points
avec le synthétique montre pourquoi une évaluation sur jeu réel est indispensable. Un
projet qui n'afficherait que 1,000 serait malhonnête.

---

## 6. Cycle MLOps

```mermaid
flowchart TD
    A["Données"] --> B["Entraînement<br/>train.py"]
    B --> C["Évaluation réelle<br/>eval_ml.py"]
    C --> D{"F1 >= 0,65 ?"}
    D -->|"non"| E["CI rouge<br/>pas de promotion"]
    D -->|"oui"| F["Artefacts<br/>joblib + json"]
    F --> G["MLflow<br/>run + métriques"]
    G --> H{"F1 >= champion + 0,02 ?"}
    H -->|"non"| I["Challenger conservé<br/>champion inchangé"]
    H -->|"oui"| J["Promotion<br/>champion.json"]
    J --> K["Service /classify"]
    K --> L["Feedback production"]
    L --> M["drift.py<br/>PSI"]
    M -->|"PSI >= 0,25"| A
    M -->|"stable"| K
```

### 6.1 MLflow

- `MLFLOW_TRACKING_URI=file:./mlruns` : fonctionne hors ligne, sans serveur.
- Run `tfidf_logreg_calibrated` : paramètres, métriques, `champion.json`, `.joblib`.
- Un serveur MLflow est optionnel (profil `mlops`), mais n'est pas nécessaire pour la
  reproductibilité.

### 6.2 Règle de promotion

```text
promouvoir si F1_macro_réel(candidat) >= F1_macro_réel(champion) + 0,02
```

- **Même jeu** d'évaluation pour les deux.
- Marge de 2 points pour éviter les promotions sur du bruit.
- `dataset_sha` et `eval_sha` sont loggés : on sait exactement sur quelles données le
  champion a été choisi.

### 6.3 Dérive

`data-platform/ml/drift.py` calcule le **PSI** (*Population Stability Index*) sur les
catégories :

| PSI | Verdict | Action |
|---|---|---|
| < 0,1 | Stable | Surveiller |
| 0,1 – 0,25 | À surveiller | Analyser les nouveaux cas |
| ≥ 0,25 | Dérive | Réentraîner |

Valeur mesurée : **0,0017 → stable**.

Si `evidently` est installé, un rapport HTML est généré ; sinon le calcul numpy prend le
relais (léger, adapté à 4 Go).

---

## 7. Portes de qualité (CI)

| Job | Commande | Seuil |
|---|---|---|
| `ml-eval` | `python scripts/eval_ml.py` | F1 réel ≥ 0,65 |
| `rag-eval` | `python scripts/eval_rag.py --compare` | hit@5 ≥ 0,30 |
| DeepEval | `python scripts/eval_deepeval.py` | citations et mots-clés |

Un modèle qui régresse bloque la CI : il ne peut pas être déployé silencieusement.

---

## 8. Model card (résumé)

| Champ | Valeur |
|---|---|
| **Usage prévu** | Pré-remplir la catégorie d'un ticket, avec validation humaine |
| **Hors scope** | Priorité, urgence, langue autre que le français, décision automatique |
| **Données** | 1 500 synthétiques + 49 réels |
| **Métriques** | F1 synthétique 1,000 · F1 réel 0,702 · CV 1,000 ± 0,000 |
| **Abstention** | Confiance < 0,60 → `OTHER` |
| **Maintenance** | Réentraîner via `train.py`, versionner `champion.json` |
| **Surveillance** | `drift.py` (PSI), F1 réel, taux d'abstention |

Le document complet est dans [`docs/models/model_card.md`](../docs/models/model_card.md).

---

## 9. Limites et risques

| Risque | Impact | Mitigation |
|---|---|---|
| Sur-apprentissage des templates | Faux sentiment de qualité | Évaluation sur jeu réel |
| Dérive du vocabulaire | Baisse de F1 | PSI + réentraînement |
| Classes déséquilibrées en production | Rappel faible | `class_weight=balanced`, feedback |
| Seuil d'abstention mal réglé | Trop ou pas assez d'`OTHER` | Seuil dans `champion.json`, ajustable |
| Français uniquement | Non couverture multilingue | Hors périmètre assumé |
| Pas de détection d'urgence | Priorisation manuelle | Hors périmètre |

---

## 10. Runbook de réentraînement

```bash
# 1. Vérifier les données
wc -l data-platform/ml/train_synthetic.csv data-platform/ml/eval_manual.csv

# 2. Entraîner
python data-platform/ml/train.py

# 3. Évaluer avec seuil bloquant
python scripts/eval_ml.py

# 4. Mesurer la dérive
python data-platform/ml/drift.py

# 5. Comparer avec le champion
cat models/champion.json

# 6. Redémarrer le service IA pour recharger le modèle
docker compose restart ai-assistant-service
```

**Critère de succès** : `eval_ml.py` sort en code 0, le F1 réel est ≥ 0,65, et la règle de
promotion (+0,02) est respectée.
