# Plan — Rendre le projet PFE crédible pour l'entreprise (ML honnête + fiabilité)

## Contexte
- Projet SmartDesk (microservices + RAG + FinOps + dbt + ML). Note actuelle ~16/20 (école), 14–15/20 (entreprise).
- Réserve principale entreprise : **F1 = 1.0 sur données synthétiques templatisées** (`data-platform/ml/train_synthetic.csv`, 15 templates × variantes) → test trivialement séparable. Le jeu réel `eval_manual.csv` (10 lignes) n'est pas utilisé dans le rapport.
- Autres points déjà corrigés (migrations V2/V3, CI rag-eval bloquant, Testcontainers, sécurité JWT) : à consolider, pas à refaire.

## Décisions
1. Périmètre : **préparation entreprise complète** (ML crédible + fiabilité/sécurité/tests/observabilité/démo).
2. Jeu réel : **étendre `eval_manual.csv`** à ~50 exemples écrits à la main (phrases variées, bruit, fautes, vocabulaire métier), `is_synthetic=false`. Pas de données anonymisées disponibles.
3. Modèle : **TF-IDF + LogisticRegression** (simple, interprétable) + **calibration de confiance** + **abstention** sous seuil (renvoie `OTHER` → validation humaine).
4. Objectif F1 : **synthétique > 0.90** (borne haute) ET **réel > 0.70** (réaliste). Le rapport doit montrer l'écart honnêtement.

## Tâches (ordonnées)

### A. ML crédible (cœur)
1. `data-platform/ml/eval_manual.csv` : passer à ~50 lignes (10 par catégorie), `is_synthetic=false`, phrases réelles variées (ex. « le VPN ne marche plus depuis la mise à jour », « je n'arrive pas à imprimer en couleur »), avec un peu de bruit/typos. Équilibrer les classes.
2. `data-platform/ml/train.py` :
   - Garder split stratifié synthétique (CV 5-fold) pour la borne haute.
   - **Ajouter une évaluation sur `eval_manual.csv`** (test réel) : F1 macro, accuracy, `classification_report` par classe, matrice de confusion.
   - Ajouter `CalibratedClassifierCV(LogisticRegression, method='sigmoid', cv=5)` et un **seuil d'abstention** τ (ex. 0.6) : si `max(proba) < τ` → prédire `OTHER` (ou `null`) pour validation humaine.
   - `champion.json` : ajouter `real_f1`, `real_accuracy`, `real_per_class`, `abstention_threshold`, `synthetic_f1`, `dataset_sha`, `eval_sha`.
   - `docs/models/classification_report.md` : **deux sections** (synthétique vs réel) + **analyse de l'écart** + limites.
   - Créer `docs/models/model_card.md` : usage prévu, hors-scope, données, métriques, limites, biais, maintenance.
3. (Optionnel recommandé) Bruiter légèrement le synthétique (typos/variants) pour éviter F1=1.0 trivial ; viser 0.90–0.98.
4. `data-platform/ml/drift.py` : rester compatible (lit train + eval_manual).

### B. Crédibilité technique (fiabilité/sécurité/tests)
5. CI ML : nouveau job `ml-eval` dans `.github/workflows/ci.yml` (ou `eval.yml`) qui installe sklearn/pandas, lance `train.py`, puis `python3 scripts/eval_ml.py --fail-under-real 0.65` (seuil réel bloquant). `scripts/eval_ml.py` : charge champion, évalue sur eval_manual, exit 1 si sous seuil.
6. Tests : conserver Testcontainers (ticket 400/201) + unitaires ; ajouter un test ML léger (`pytest` sur `scripts/eval_ml.py` ou un test de non-régression du classifieur).
7. Fiabilité : vérifier que `init_schema` (migrations) + `_ensure_objects` ne cassent pas le démarrage ; ajouter un `GET /api/ai/ready` (readiness) si absent.
8. Observabilité : ajouter un dashboard Grafana `docker/grafana/provisioning/dashboards/roi.json` (panels sur `v_roi_daily` via datasource PostgreSQL) — la datasource existe déjà.

### C. Démo & documentation (soutenance/entretien)
9. `DEMO.md` : script de démonstration en 10 min (login → ticket + suggestion IA → chat RAG sourcé → ROI → classifieur + abstention → dbt/marts), avec résultats attendus et captures.
10. Mettre à jour `README.md` (section ML honnête + model card + démo) et `ARCHITECTURE.md` (job ML CI, calibration/abstention).

## Fichiers impactés
- `data-platform/ml/eval_manual.csv`, `train.py`, `drift.py`
- `scripts/eval_ml.py` (nouveau)
- `.github/workflows/ci.yml` (job ml-eval)
- `docs/models/classification_report.md`, `docs/models/model_card.md` (nouveau)
- `docker/grafana/provisioning/dashboards/roi.json` (nouveau)
- `DEMO.md` (nouveau), `README.md`, `ARCHITECTURE.md`
- `ai-service/app/main.py` (readiness, si absent)

## Risques
- F1 réel < 0.8 : **attendu et assumé** (c'est l'honnêteté scientifique) ; seuil CI réel fixé à 0.65.
- Bruiter le synthétique peut baisser le F1 synthétique : viser 0.90–0.98, pas 1.0.
- Testcontainers en CI nécessite Docker (disponible sur ubuntu-latest).
- Ne pas casser le build : valider `train.py`, `pytest`, `compileall`, YAML/XML.

## Validation
1. `.venv-win/Scripts/python.exe data-platform/ml/train.py` → vérifier `real_f1`, `synthetic_f1`, `model_card.md`, `classification_report.md`.
2. `.venv-win/Scripts/python.exe scripts/eval_ml.py --fail-under-real 0.65` → exit 0.
3. `python -m compileall ai-service/app scripts` ; validation YAML/XML.
4. `docker compose --profile core up -d --build` + smoke (health, ROI, classify avec abstention).
5. Grafana : dashboard ROI visible.

## Hors scope
- Données réelles anonymisées (non disponibles), Metabase, déploiement k8s réel, réentraînement automatique en continu.