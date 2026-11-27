"""Évaluation ML honnête (seuil bloquant) — à lancer en CI et en local.

Charge le modèle champion (models/champion.joblib) et l'évalue sur le jeu RÉEL
(data-platform/ml/eval_manual.csv) avec abstention. Échoue (exit 1) si le F1
macro réel est sous le seuil.

Usage :
    python3 scripts/eval_ml.py --fail-under-real 0.65
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, f1_score

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHAMPION = ROOT / "models" / "champion.joblib"
CHAMPION_JSON = ROOT / "models" / "champion.json"
EVAL_CSV = ROOT / "data-platform" / "ml" / "eval_manual.csv"
LABELS = ["RESEAU", "ACCES", "MATERIEL", "LOGICIEL", "EMAIL"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-under-real", type=float, default=0.65)
    parser.add_argument("--json", default=str(ROOT / ".run" / "ml_eval.json"))
    args = parser.parse_args()

    if not CHAMPION.exists():
        print(f"✗ Modèle absent : {CHAMPION} (lancez train.py)")
        return 1

    meta = json.loads(CHAMPION_JSON.read_text(encoding="utf-8")) if CHAMPION_JSON.exists() else {}
    threshold = float(meta.get("abstention_threshold", 0.60))
    model = joblib.load(CHAMPION)

    df = pd.read_csv(EVAL_CSV)
    X = df["text"].tolist()
    y = df["category"].tolist()
    proba = model.predict_proba(X)
    classes = list(model.classes_)
    y_pred, abstained = [], 0
    for row in proba:
        if float(np.max(row)) < threshold:
            y_pred.append("OTHER")
            abstained += 1
        else:
            y_pred.append(classes[int(np.argmax(row))])

    f1 = float(f1_score(y, y_pred, average="macro", labels=LABELS, zero_division=0))
    acc = float(accuracy_score(y, y_pred))
    report = classification_report(y, y_pred, labels=LABELS, output_dict=True, zero_division=0)

    os.makedirs(os.path.dirname(args.json), exist_ok=True)
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"real_f1": round(f1, 4), "accuracy": round(acc, 4),
                   "abstained": abstained, "n": len(y), "per_class": report}, fh,
                  ensure_ascii=False, indent=2)

    print(f"F1 réel = {f1:.4f} | accuracy = {acc:.4f} | abstentions = {abstained}/{len(y)}")
    if f1 < args.fail_under_real:
        print(f"✗ ÉCHEC : F1 réel {f1:.4f} < seuil {args.fail_under_real}")
        return 1
    print(f"✓ F1 réel conforme au seuil ({args.fail_under_real})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())