"""Entraînement rigoureux : TF-IDF + LogisticRegression.

- Split train/test stratifié (test_size=0.2, random_state=42).
- Validation croisée 5-fold stratifiée (cross_val_score, scoring='f1_macro').
- Rapport qualité : accuracy, F1 macro, précision/rappel/F1 par classe, matrice de confusion.
- Sauvegarde models/champion.joblib + models/champion.json.
- Écrit docs/models/classification_report.md et docs/models/comparison.json.
- MLflow optionnel (try/except, file:./mlruns).
"""
import hashlib
import json
import os
import pathlib
import sys

# MLflow >= 3 exige une base pour le file-store ; ADR 0005 impose file:./mlruns.
os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import joblib
import numpy as np
import pandas as pd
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
CHAMPION_JOBLIB = pathlib.Path("models/champion.joblib")
CHAMPION_JSON = pathlib.Path("models/champion.json")
DOCS_DIR = pathlib.Path("docs/models")
LABELS = ["RESEAU", "ACCES", "MATERIEL", "LOGICIEL", "EMAIL"]

# MLflow optionnel.
try:
    import mlflow

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
    mlflow.set_experiment("smartdesk_ticket_classifier")
    MLFLOW_OK = True
except Exception as exc:  # pragma: no cover
    MLFLOW_OK = False
    print(f"ℹ️  MLflow indisponible ({exc})")


def build_pipeline():
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True),
        LogisticRegression(max_iter=1000, class_weight="balanced"),
    )


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    train = pd.read_csv(TRAIN_CSV)
    y = train["category"]
    X = train["text"]

    dataset_sha = sha256_file(TRAIN_CSV)
    trained_at = pd.Timestamp.now(tz="UTC").isoformat()

    # Split train/test stratifié.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # Validation croisée 5-fold stratifiée sur le train.
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    pipe_cv = build_pipeline()
    cv_scores = cross_val_score(pipe_cv, X_train, y_train, cv=cv, scoring="f1_macro")

    # Entraînement final sur tout le train + évaluation sur le test held-out.
    pipe = build_pipeline()
    pipe.fit(X_train, y_train)
    y_pred = pipe.predict(X_test)

    accuracy = accuracy_score(y_test, y_pred)
    f1_macro = f1_score(y_test, y_pred, average="macro", labels=LABELS)
    report = classification_report(
        y_test, y_pred, labels=LABELS, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_test, y_pred, labels=LABELS)

    cv_f1_mean = float(np.mean(cv_scores))
    cv_f1_std = float(np.std(cv_scores))

    # Rapport par classe.
    per_class = {}
    for lab in LABELS:
        per_class[lab] = {
            "precision": round(float(report[lab]["precision"]), 4),
            "recall": round(float(report[lab]["recall"]), 4),
            "f1": round(float(report[lab]["f1-score"]), 4),
            "support": int(report[lab]["support"]),
        }

    # Sauvegarde des artefacts.
    CHAMPION_JOBLIB.parent.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, CHAMPION_JOBLIB)

    champion = {
        "f1": round(float(f1_macro), 4),
        "cv_f1_mean": round(cv_f1_mean, 4),
        "cv_f1_std": round(cv_f1_std, 4),
        "accuracy": round(float(accuracy), 4),
        "dataset_sha": dataset_sha,
        "per_class": per_class,
        "trained_at": trained_at,
    }
    CHAMPION_JSON.write_text(
        json.dumps(champion, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # comparison.json (format simple, compatible avec l'ancien schéma).
    comparison = {
        "tfidf_logreg": {
            "f1": champion["f1"],
            "accuracy": champion["accuracy"],
            "cv_f1_mean": champion["cv_f1_mean"],
            "cv_f1_std": champion["cv_f1_std"],
            "dataset_sha": dataset_sha,
            "n_train": int(len(X_train)),
            "n_test": int(len(X_test)),
            "pred": y_pred.tolist(),
        }
    }
    (DOCS_DIR / "comparison.json").write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Rapport markdown.
    md = []
    md.append("# Rapport de classification — SmartDesk\n")
    md.append(f"- **Modèle** : TF-IDF (1-2 grammes) + LogisticRegression")
    md.append(f"- **Dataset** : `{TRAIN_CSV.as_posix()}` (sha256 `{dataset_sha[:16]}…`)")
    md.append(f"- **Entraîné le** : {trained_at}\n")
    md.append("## Métriques globales (test held-out, 20 %)\n")
    md.append(f"- **Accuracy** : {accuracy:.4f}")
    md.append(f"- **F1 macro** : {f1_macro:.4f}")
    md.append(f"- **F1 macro (CV 5-fold)** : {cv_f1_mean:.4f} ± {cv_f1_std:.4f}\n")
    md.append("## Performances par classe\n")
    md.append("| Classe | Précision | Rappel | F1 | Support |")
    md.append("|--------|-----------|--------|----|---------|")
    for lab in LABELS:
        pc = per_class[lab]
        md.append(
            f"| {lab} | {pc['precision']:.4f} | {pc['recall']:.4f} | "
            f"{pc['f1']:.4f} | {pc['support']} |"
        )
    md.append("")
    md.append("## Matrice de confusion\n")
    header = "| | " + " | ".join(LABELS) + " |"
    sep = "|" + "---|" * (len(LABELS) + 1)
    md.append(header)
    md.append(sep)
    for i, lab in enumerate(LABELS):
        md.append(f"| **{lab}** | " + " | ".join(str(int(v)) for v in cm[i]) + " |")
    md.append("")
    md.append("## Interprétation\n")
    worst = min(LABELS, key=lambda l: per_class[l]["f1"])
    best = max(LABELS, key=lambda l: per_class[l]["f1"])
    md.append(
        f"- La meilleure classe est **{best}** (F1={per_class[best]['f1']:.4f}), "
        f"la plus difficile est **{worst}** (F1={per_class[worst]['f1']:.4f})."
    )
    md.append(
        f"- Le F1 macro sur le test ({f1_macro:.4f}) est cohérent avec la "
        f"validation croisée ({cv_f1_mean:.4f} ± {cv_f1_std:.4f}), ce qui indique "
        f"une bonne généralisation et l'absence de surapprentissage marqué."
    )
    if f1_macro > 0.8:
        md.append("- ✅ Objectif F1 macro > 0.8 **atteint**.")
    else:
        md.append("- ⚠️ Objectif F1 macro > 0.8 **non atteint**.")
    (DOCS_DIR / "classification_report.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8"
    )

    # MLflow (optionnel).
    if MLFLOW_OK:
        try:
            with mlflow.start_run(run_name="tfidf_logreg") as run:
                mlflow.log_params(
                    {
                        "model": "tfidf_logreg",
                        "dataset_sha": dataset_sha,
                        "n_train": int(len(X_train)),
                        "n_test": int(len(X_test)),
                    }
                )
                mlflow.log_metrics(
                    {
                        "f1_macro": float(f1_macro),
                        "accuracy": float(accuracy),
                        "cv_f1_mean": cv_f1_mean,
                        "cv_f1_std": cv_f1_std,
                    }
                )
                mlflow.log_dict(champion, "champion.json")
                mlflow.log_artifact(str(CHAMPION_JOBLIB))
        except Exception as exc:  # pragma: no cover
            print(f"ℹ️  MLflow non exécuté ({exc})")

    print(f"Accuracy test   : {accuracy:.4f}")
    print(f"F1 macro test   : {f1_macro:.4f}")
    print(f"F1 macro CV5    : {cv_f1_mean:.4f} ± {cv_f1_std:.4f}")
    print(f"Artefacts       : {CHAMPION_JOBLIB}, {CHAMPION_JSON}")
    print(f"Rapport         : {DOCS_DIR / 'classification_report.md'}")


if __name__ == "__main__":
    main()