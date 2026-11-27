import json, pathlib, sys, numpy as np, pandas as pd
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
try:
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset
    print("ℹ️  Evidently disponible : rapport HTML généré")
    ref = pd.read_csv("data-platform/ml/train_synthetic.csv")
    cur = pd.read_csv("data-platform/ml/eval_manual.csv")
    r = Report(metrics=[DataDriftPreset()]); r.run(reference_data=ref, current_data=cur)
    r.save_html("docs/models/drift.html")
except ImportError:
    print("ℹ️  Evidently absent → PSI calculé en numpy (léger, 4 Go de RAM)")
def psi(a, b, eps=1e-6):
    keys = sorted(set(a) | set(b)); out=0.0
    for k in keys:
        p = max(a.count(k)/max(len(a),1), eps); q = max(b.count(k)/max(len(b),1), eps)
        out += (q-p)*np.log(q/p)
    return float(out)
ref = pd.read_csv("data-platform/ml/train_synthetic.csv").category.tolist()
cur = pd.read_csv("data-platform/ml/eval_manual.csv").category.tolist()
v = psi(ref, cur)
verdict = "stable" if v<0.1 else ("surveiller" if v<0.25 else "dérive")
pathlib.Path("docs/models").mkdir(parents=True, exist_ok=True)
pathlib.Path("docs/models/drift.json").write_text(json.dumps({"psi":v,"verdict":verdict},indent=2))
print(f"✅ PSI={v:.3f} → {verdict}")
