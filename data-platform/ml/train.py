"""Entraînement rigoureux : TF-IDF + LogisticRegression (calibré).

- Split train/test stratifié (test_size=0.2, random_state=42) sur le synthétique.
- Validation croisée 5-fold stratifiée (scoring='f1_macro').
- Calibration de la confiance (CalibratedClassifierCV, sigmoid) + seuil d'abstention.
- Évaluation HONNÊTE sur un jeu RÉEL écrit à la main (eval_manual.csv) : F1 réel.
- Rapport : synthétique (borne haute) VS réel (réaliste) + écart + limites.
- Artefacts : models/champion.joblib, models/champion.json (avec real_f1, abstention_threshold).
- docs/models/classification_report.md + model_card.md + comparison.json.
- MLflow optionnel (try/except, file:./mlruns).
"""
import hashlib
import json
import os
import pathlib
import sys

os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline

TRAIN_CSV = pathlib.Path("data-platform/ml/train_synthetic.csv")
EVAL_CSV = pathlib.Path("data-platform/ml/eval_manual.csv")
CHAMPION_JOBLIB = pathlib.Path("models/champion.joblib")
CHAMPION_JSON = pathlib.Path("models/champion.json")
DOCS_DIR = pathlib.Path("docs/models")
LABELS = ["RESEAU", "ACCES", "MATERIEL", "LOGICIEL", "EMAIL"]
ABSTENTION_THRESHOLD = float(os.getenv("ML_ABSTENTION_THRESHOLD", "0.60"))

try:
    import mlflow

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
    mlflow.set_experiment("smartdesk_ticket_classifier")
    MLFLOW_OK = True
except Exception as exc:  # pragma: no cover
    MLFLOW_OK = False
    print(f"ℹ️  MLflow indisponible ({exc})")


def build_base():
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True),
        LogisticRegression(max_iter=1000, class_weight="balanced"),
    )


def build_champion():
    # Modèle calibré : predict_proba fiable pour l'abstention.
    return CalibratedClassifierCV(build_base(), method="sigmoid", cv=5)


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def per_class_dict(report):
    out = {}
    for lab in LABELS:
        out[lab] = {
            "precision": round(float(report[lab]["precision"]), 4),
            "recall": round(float(report[lab]["recall"]), 4),
            "f1": round(float(report[lab]["f1-score"]), 4),
            "support": int(report[lab]["support"]),
        }
    return out


def evaluate_real(model):
    """Évalue sur le jeu RÉEL (eval_manual) avec abstention."""
    eval_df = pd.read_csv(EVAL_CSV)
    X_real = eval_df["text"].tolist()
    y_real = eval_df["category"].tolist()
    proba = model.predict_proba(X_real)
    classes = list(model.classes_)
    y_pred = []
    abstained = 0
    for row in proba:
        if float(np.max(row)) < ABSTENTION_THRESHOLD:
            y_pred.append("OTHER")
            abstained += 1
        else:
            y_pred.append(classes[int(np.argmax(row))])
    report = classification_report(
        y_real, y_pred, labels=LABELS, output_dict=True, zero_division=0
    )
    return {
        "f1": round(float(f1_score(y_real, y_pred, average="macro", labels=LABELS, zero_division=0)), 4),
        "accuracy": round(float(accuracy_score(y_real, y_pred)), 4),
        "per_class": per_class_dict(report),
        "abstained": abstained,
        "n": len(y_real),
        "confusion": confusion_matrix(y_real, y_pred, labels=LABELS).tolist(),
    }


def main():
    train = pd.read_csv(TRAIN_CSV)
    y = train["category"]
    X = train["text"]

    dataset_sha = sha256_file(TRAIN_CSV)
    eval_sha = sha256_file(EVAL_CSV)
    trained_at = pd.Timestamp.now(tz="UTC").isoformat()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(build_base(), X_train, y_train, cv=cv, scoring="f1_macro")
    cv_f1_mean = float(np.mean(cv_scores))
    cv_f1_std = float(np.std(cv_scores))

    # Champion calibré.
    model = build_champion()
    model.fit(X_train, y_train)

    # Évaluation synthétique (borne haute).
    y_pred = model.predict(X_test)
    syn_accuracy = accuracy_score(y_test, y_pred)
    syn_f1 = f1_score(y_test, y_pred, average="macro", labels=LABELS)
    syn_report = classification_report(y_test, y_pred, labels=LABELS, output_dict=True, zero_division=0)
    syn_cm = confusion_matrix(y_test, y_pred, labels=LABELS)

    # Évaluation RÉELLE (honnête).
    real = evaluate_real(model)

    # Artefacts.
    CHAMPION_JOBLIB.parent.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, CHAMPION_JOBLIB)

    champion = {
        "f1": round(float(syn_f1), 4),
        "synthetic_f1": round(float(syn_f1), 4),
        "real_f1": real["f1"],
        "real_accuracy": real["accuracy"],
        "cv_f1_mean": round(cv_f1_mean, 4),
        "cv_f1_std": round(cv_f1_std, 4),
        "accuracy": round(float(syn_accuracy), 4),
        "abstention_threshold": ABSTENTION_THRESHOLD,
        "dataset_sha": dataset_sha,
        "eval_sha": eval_sha,
        "per_class": per_class_dict(syn_report),
        "real_per_class": real["per_class"],
        "trained_at": trained_at,
    }
    CHAMPION_JSON.write_text(json.dumps(champion, indent=2, ensure_ascii=False), encoding="utf-8")

    comparison = {
        "tfidf_logreg_calibrated": {
            "synthetic": {"f1": champion["synthetic_f1"], "accuracy": champion["accuracy"]},
            "real": {"f1": real["f1"], "accuracy": real["accuracy"], "abstained": real["abstained"], "n": real["n"]},
            "cv_f1_mean": champion["cv_f1_mean"],
            "cv_f1_std": champion["cv_f1_std"],
            "abstention_threshold": ABSTENTION_THRESHOLD,
            "dataset_sha": dataset_sha,
            "eval_sha": eval_sha,
        }
    }
    (DOCS_DIR / "comparison.json").write_text(json.dumps(comparison, indent=2, ensure_ascii=False), encoding="utf-8")

    # Rapport markdown (2 sections + écart).
    md = []
    md.append("# Rapport de classification — SmartDesk\n")
    md.append("- **Modèle** : TF-IDF (1-2 g) + LogisticRegression **calibré** (sigmoid) + abstention")
    md.append(f"- **Seuil d'abstention** : {ABSTENTION_THRESHOLD} (confiance < seuil → `OTHER`, validation humaine)")
    md.append(f"- **Dataset synthétique** : `{TRAIN_CSV.as_posix()}` (sha256 `{dataset_sha[:16]}…`)")
    md.append(f"- **Jeu réel** : `{EVAL_CSV.as_posix()}` (sha256 `{eval_sha[:16]}…`, {real['n']} exemples écrits à la main)")
    md.append(f"- **Entraîné le** : {trained_at}\n")

    md.append("## 1) Synthétique (borne haute, split 20 %)\n")
    md.append(f"- **Accuracy** : {syn_accuracy:.4f}")
    md.append(f"- **F1 macro** : {syn_f1:.4f}")
    md.append(f"- **F1 macro (CV 5-fold)** : {cv_f1_mean:.4f} ± {cv_f1_std:.4f}\n")
    md.append("| Classe | Précision | Rappel | F1 | Support |")
    md.append("|--------|-----------|--------|----|---------|")
    for lab in LABELS:
        pc = champion["per_class"][lab]
        md.append(f"| {lab} | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1']:.4f} | {pc['support']} |")
    md.append("")
    md.append("## 2) Réel (honnête, écrit à la main)\n")
    md.append(f"- **Accuracy** : {real['accuracy']:.4f}")
    md.append(f"- **F1 macro** : {real['f1']:.4f}")
    md.append(f"- **Abstentions** : {real['abstained']} / {real['n']} (confiance < {ABSTENTION_THRESHOLD})\n")
    md.append("| Classe | Précision | Rappel | F1 | Support |")
    md.append("|--------|-----------|--------|----|---------|")
    for lab in LABELS:
        pc = real["per_class"][lab]
        md.append(f"| {lab} | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1']:.4f} | {pc['support']} |")
    md.append("")
    md.append("## 3) Analyse de l'écart & limites\n")
    gap = champion["synthetic_f1"] - real["f1"]
    md.append(f"- Écart synthétique − réel : **{gap:+.4f}** (F1).")
    md.append("- Le synthétique est templatisé → il surestime la performance (borne haute).")
    md.append("- Le jeu réel (phrases variées, bruit) reflète mieux la production ; l'écart est **assumé et documenté**.")
    md.append("- L'abstention sous seuil renvoie `OTHER` → validation humaine (pas de faux positif silencieux).")
    md.append("- Limites : français uniquement, 5 catégories, pas de données personnelles réelles.")
    if real["f1"] > 0.7:
        md.append("- ✅ Objectif F1 réel > 0.70 **atteint**.")
    else:
        md.append("- ⚠️ Objectif F1 réel > 0.70 **non atteint** (à surveiller).")
    (DOCS_DIR / "classification_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # Model card.
    mc = []
    mc.append("# Model Card — Classifieur de tickets SmartDesk\n")
    mc.append("## Usage prévu\n")
    mc.append("- Catégoriser un ticket (RESEAU, ACCES, MATERIEL, LOGICIEL, EMAIL) pour pré-remplir le champ catégorie.")
    mc.append("- **Validation humaine obligatoire** : la suggestion n'est jamais appliquée sans confirmation.")
    mc.append("## Données\n")
    mc.append(f"- Entraînement : {real['n'] and len(train)} exemples synthétiques (sha256 `{dataset_sha[:16]}…`).")
    mc.append(f"- Évaluation : {real['n']} exemples réels écrits à la main (sha256 `{eval_sha[:16]}…`).")
    mc.append("## Métriques\n")
    mc.append(f"- F1 synthétique : {champion['synthetic_f1']:.4f} | F1 réel : {real['f1']:.4f} | CV : {cv_f1_mean:.4f} ± {cv_f1_std:.4f}")
    mc.append(f"- Abstention : confiance < {ABSTENTION_THRESHOLD} → `OTHER`.")
    mc.append("## Limites & hors-scope\n")
    mc.append("- Français uniquement, 5 catégories, pas de détection de priorité/urgence.")
    mc.append("- Modèle simple (TF-IDF + LogReg) privilégié pour l'interprétabilité et la maintenance.")
    mc.append("## Maintenance\n")
    mc.append("- Réentraîner via `python data-platform/ml/train.py` ; versionner `champion.json` (dataset_sha).")
    mc.append("- Surveiller la dérive (`drift.py`, PSI) et le F1 réel.")
    (DOCS_DIR / "model_card.md").write_text("\n".join(mc) + "\n", encoding="utf-8")

    if MLFLOW_OK:
        try:
            with mlflow.start_run(run_name="tfidf_logreg_calibrated") as run:
                mlflow.log_params({
                    "model": "tfidf_logreg_calibrated",
                    "dataset_sha": dataset_sha,
                    "abstention_threshold": ABSTENTION_THRESHOLD,
                    "n_train": int(len(X_train)),
                    "n_test": int(len(X_test)),
                })
                mlflow.log_metrics({
                    "synthetic_f1": float(syn_f1),
                    "real_f1": float(real["f1"]),
                    "cv_f1_mean": cv_f1_mean,
                    "cv_f1_std": cv_f1_std,
                })
                mlflow.log_dict(champion, "champion.json")
                mlflow.log_artifact(str(CHAMPION_JOBLIB))
        except Exception as exc:  # pragma: no cover
            print(f"ℹ️  MLflow non exécuté ({exc})")

    print(f"Synthétique  : accuracy={syn_accuracy:.4f}  F1={syn_f1:.4f}")
    print(f"Réel         : accuracy={real['accuracy']:.4f}  F1={real['f1']:.4f}  abstentions={real['abstained']}/{real['n']}")
    print(f"CV5          : F1={cv_f1_mean:.4f} ± {cv_f1_std:.4f}")
    print(f"Artefacts    : {CHAMPION_JOBLIB}, {CHAMPION_JSON}")
    print(f"Rapport      : {DOCS_DIR / 'classification_report.md'}")
    print(f"Model card   : {DOCS_DIR / 'model_card.md'}")


if __name__ == "__main__":
    main()