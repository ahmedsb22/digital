# Rapport de classification — SmartDesk

- **Modèle** : TF-IDF (1-2 grammes) + LogisticRegression
- **Dataset** : `data-platform/ml/train_synthetic.csv` (sha256 `fc311ddc3d4b342a…`)
- **Entraîné le** : 2026-11-27T18:46:17.780586+00:00

## Métriques globales (test held-out, 20 %)

- **Accuracy** : 1.0000
- **F1 macro** : 1.0000
- **F1 macro (CV 5-fold)** : 1.0000 ± 0.0000

## Performances par classe

| Classe | Précision | Rappel | F1 | Support |
|--------|-----------|--------|----|---------|
| RESEAU | 1.0000 | 1.0000 | 1.0000 | 60 |
| ACCES | 1.0000 | 1.0000 | 1.0000 | 60 |
| MATERIEL | 1.0000 | 1.0000 | 1.0000 | 60 |
| LOGICIEL | 1.0000 | 1.0000 | 1.0000 | 60 |
| EMAIL | 1.0000 | 1.0000 | 1.0000 | 60 |

## Matrice de confusion

| | RESEAU | ACCES | MATERIEL | LOGICIEL | EMAIL |
|---|---|---|---|---|---|
| **RESEAU** | 60 | 0 | 0 | 0 | 0 |
| **ACCES** | 0 | 60 | 0 | 0 | 0 |
| **MATERIEL** | 0 | 0 | 60 | 0 | 0 |
| **LOGICIEL** | 0 | 0 | 0 | 60 | 0 |
| **EMAIL** | 0 | 0 | 0 | 0 | 60 |

## Interprétation

- La meilleure classe est **RESEAU** (F1=1.0000), la plus difficile est **RESEAU** (F1=1.0000).
- Le F1 macro sur le test (1.0000) est cohérent avec la validation croisée (1.0000 ± 0.0000), ce qui indique une bonne généralisation et l'absence de surapprentissage marqué.
- ✅ Objectif F1 macro > 0.8 **atteint**.
