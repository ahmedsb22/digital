"""Comparaison reproductible : TF-IDF+LogReg vs LLM zero-shot (via passerelle)."""
import hashlib, json, os, sys, pathlib
# MLflow >= 3 exige une base pour le file-store ; ADR 0005 impose file:./mlruns.
os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import numpy as np, pandas as pd, mlflow, joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.metrics import f1_score, confusion_matrix

train = pd.read_csv("data-platform/ml/train_synthetic.csv")
ev    = pd.read_csv("data-platform/ml/eval_manual.csv")
digest = hashlib.sha256(pathlib.Path("data-platform/ml/eval_manual.csv").read_bytes()).hexdigest()[:16]
mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
mlflow.set_experiment("smartdesk_ticket_classifier")

def bootstrap_ci(y, pred, n=1000):
    rng = np.random.default_rng(0); scores=[]
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if len(set(y[idx]))>1: scores.append(f1_score(y[idx], pred[idx], average="macro"))
    return float(np.percentile(scores,2.5)), float(np.percentile(scores,97.5))

results={}
with mlflow.start_run(run_name="tfidf_logreg") as run:
    pipe = make_pipeline(TfidfVectorizer(ngram_range=(1,2), min_df=1),
                         LogisticRegression(max_iter=1000))
    pipe.fit(train.text, train.category)
    pred = pipe.predict(ev.text)
    f1 = f1_score(ev.category, pred, average="macro"); lo,hi = bootstrap_ci(ev.category.values, pred)
    mlflow.log_params({"model":"tfidf_logreg","dataset_sha":digest,"n_train":len(train)})
    mlflow.log_metrics({"f1_macro":f1,"f1_ci_low":lo,"f1_ci_high":hi})
    mlflow.log_dict({"labels":sorted(set(train.category)),
                     "confusion":confusion_matrix(ev.category,pred).tolist()}, "eval.json")
    joblib.dump(pipe, "models/challenger.joblib")
    mlflow.log_artifact("models/challenger.joblib")
    results["tfidf_logreg"]={"f1":f1,"ci":[lo,hi],"pred":pred.tolist()}
    print(f"TF-IDF+LogReg : F1 macro={f1:.3f} IC95=[{lo:.3f},{hi:.3f}]")

# LLM zero-shot via la passerelle ( facultatif : nécessite un fournisseur actif )
try:
    sys.path.insert(0, "ai-service")
    from app.llm import llm
    labels = sorted(set(train.category))
    prompt = "Classe ce ticket dans une catégorie: "+", ".join(labels)+'. JSON: {"category":"..."}'
    zs=[]
    with mlflow.start_run(run_name="llm_zero_shot"):
        for t in ev.text:
            try: zs.append(llm.json_answer("classify", prompt, t).get("category","OTHER"))
            except Exception: zs.append("OTHER")
        f1z = f1_score(ev.category, zs, average="macro")
        mlflow.log_params({"model":"llm_zero_shot","provider":llm.name}); mlflow.log_metric("f1_macro",f1z)
        results["llm_zero_shot"]={"f1":f1z,"pred":zs}
        print(f"LLM zero-shot : F1 macro={f1z:.3f}")
except Exception as exc:
    print(f"ℹ️  LLM zero-shot non exécuté ({exc})")

# Règle de promotion : F1 >= champion + delta, sinon on garde le champion
champ = pathlib.Path("models/champion.json")
delta = 0.02
new_f1 = results["tfidf_logreg"]["f1"]
old = json.loads(champ.read_text())["f1"] if champ.exists() else -1
if new_f1 >= old + delta:
    joblib.dump(joblib.load("models/challenger.joblib"), "models/champion.joblib")
    champ.write_text(json.dumps({"f1":new_f1,"dataset_sha":digest}))
    try:
        mlflow.register_model(f"runs:/{run.info.run_id}/challenger.joblib","ticket_classifier")
    except Exception: pass
    print(f"✅ PROMOTION : {old:.3f} → {new_f1:.3f}")
else:
    print(f"⛔ REFUS de promotion : {new_f1:.3f} < {old:.3f}+{delta}")
pathlib.Path("docs/models").mkdir(parents=True, exist_ok=True)
pathlib.Path("docs/models/comparison.json").write_text(json.dumps(results,indent=2,ensure_ascii=False))
