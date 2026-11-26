# ADR 0005 — MLflow en file-store local + alias champion/challenger
## Contexte
Un serveur MLflow + Postgres ajoute ~600 Mo ; entraînement ponctuel sur 4 Go.
## Décision
`MLFLOW_TRACKING_URI=file:./mlruns` par défaut (serveur optionnel via profil `mlops`).
Promotion par **fichier `models/champion.json` + alias MLflow** (les « stages » sont
dépréciés). Règle : `F1_macro ≥ champion + 0.02` sur le **même** jeu manuel, sinon refus.
## Alternatives écartées
Stages MLflow (dépréciés), DVC (lourd pour 310 lignes), registre distant (coût).
## Conséquences
+ Reproductible (`dataset_sha` logué), fonctionne hors ligne.
− Pas de registre partagé multi-utilisateurs tant que le serveur n'est pas lancé.
