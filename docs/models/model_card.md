# Model Card — Classifieur de tickets SmartDesk

## Usage prévu

- Catégoriser un ticket (RESEAU, ACCES, MATERIEL, LOGICIEL, EMAIL) pour pré-remplir le champ catégorie.
- **Validation humaine obligatoire** : la suggestion n'est jamais appliquée sans confirmation.
## Données

- Entraînement : 1500 exemples synthétiques (sha256 `fc311ddc3d4b342a…`).
- Évaluation : 49 exemples réels écrits à la main (sha256 `c2f688d7d2781c82…`).
## Métriques

- F1 synthétique : 1.0000 | F1 réel : 0.7020 | CV : 1.0000 ± 0.0000
- Abstention : confiance < 0.6 → `OTHER`.
## Limites & hors-scope

- Français uniquement, 5 catégories, pas de détection de priorité/urgence.
- Modèle simple (TF-IDF + LogReg) privilégié pour l'interprétabilité et la maintenance.
## Maintenance

- Réentraîner via `python data-platform/ml/train.py` ; versionner `champion.json` (dataset_sha).
- Surveiller la dérive (`drift.py`, PSI) et le F1 réel.
