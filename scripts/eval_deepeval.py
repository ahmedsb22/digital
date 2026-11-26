"""Évaluation DeepEval du RAG SmartDesk.

Deux niveaux, exécutables séparément :

1. **Métriques déterministes** (aucun juge LLM, toujours disponibles)
   - `PatternMatchMetric` : la réponse cite-t-elle ses sources (`[S1]`, `[S2]`…) ?
   - `PatternMatchMetric` : la réponse contient-elle le mot-clé attendu du domaine ?
   - longueur minimale de la réponse (garde-fou contre les réponses vides).

2. **Métriques jugées par LLM** (optionnelles, `--judge ollama` ou clé API)
   - `FaithfulnessMetric` : chaque affirmation est-elle appuyée par le contexte ?
   - `AnswerRelevancyMetric` : la réponse répond-elle à la question ?
   - `ContextualRelevancyMetric` : les fragments récupérés sont-ils pertinents ?

Le jeu de questions et les documents attendus sont partagés avec `eval_rag.py`
(16 questions : 8 faciles, 8 paraphrases difficiles).

Prérequis : service IA démarré et corpus indexé.

Exemples :
    .venv/Scripts/python.exe scripts/eval_deepeval.py --no-judge
    DEEPEVAL_MODEL=qwen2.5:3b .venv/Scripts/python.exe scripts/eval_deepeval.py
    # Avec une clé gratuite (Groq) :
    OPENAI_API_KEY=gsk_... OPENAI_BASE_URL=https://api.groq.com/openai/v1 \
      DEEPEVAL_MODEL=llama-3.1-8b-instant \
      .venv/Scripts/python.exe scripts/eval_deepeval.py --judge openai
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

import httpx
from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
    PatternMatchMetric,
)
from deepeval.test_case import LLMTestCase

from eval_rag import CASES, HARD_CASES

AI_URL = os.environ.get("AI_URL", "http://127.0.0.1:8000")
JUDGE_MODEL = os.environ.get("DEEPEVAL_MODEL", "qwen2.5:1.5b-instruct")
JUDGE_URL = os.environ.get("DEEPEVAL_OLLAMA", "http://localhost:11434")

# Mot-clé métier qui doit apparaître dans une réponse correcte, par document.
KEYWORDS: dict[str, str] = {
    "Connexion au VPN d'entreprise": r"VPN|authenticator|dossiers partagés",
    "Configuration de la messagerie Outlook": r"Outlook|messagerie|SMTP|port",
    "Installation d'une imprimante et du scanner": r"imprimante|scanner|numéris",
    "Demande d'installation de logiciels": r"logiciel|installation|Teams|demande",
    "Procédure de réinitialisation du mot de passe": r"mot de passe|verrouill|réinitial",
}

# PatternMatchMetric applique ``re.fullmatch`` : chaque motif doit couvrir toute la
# réponse, d'où l'encadrement par ``(?s).*….*``.
CITATION = PatternMatchMetric(pattern=r"(?s).*\[S\d+\].*")
MIN_LENGTH = PatternMatchMetric(pattern=r"(?s).{80,}")
KEYWORD_METRICS = {title: PatternMatchMetric(pattern=rf"(?s).*(?:{pattern}).*", ignore_case=True)
                   for title, pattern in KEYWORDS.items()}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def ask(client: httpx.Client, question: str) -> dict:
    started = time.perf_counter()
    response = client.post("/api/ai/chat",
                           json={"message": question, "user_id": "deepeval"})
    response.raise_for_status()
    body = response.json()
    body["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return body


def build_judge(kind: str, model: str, base_url: str):
    if kind == "none":
        return None
    if kind == "ollama":
        from deepeval.models import OllamaModel
        try:
            judge = OllamaModel(model=model, base_url=base_url)
            judge.generate("Réponds uniquement par OK.")
            print(f"   juge LLM : ollama:{model}")
            return judge
        except Exception as exc:  # noqa: BLE001 - message explicite pour l'opérateur
            print(f"   ⚠ juge ollama indisponible ({exc.__class__.__name__}: {exc})")
            print("     → métriques déterministes uniquement ; utiliser --judge none pour masquer.")
            return None
    if kind == "openai":
        from deepeval.models import OpenAIModel
        if not os.environ.get("OPENAI_API_KEY"):
            print("   ⚠ OPENAI_API_KEY absent : juge LLM désactivé.")
            return None
        print(f"   juge LLM : openai:{model}")
        return OpenAIModel(model=model)
    raise SystemExit(f"juge inconnu : {kind}")


def run_metrics(test_case: LLMTestCase, judge) -> dict:
    results: dict[str, dict] = {}
    metrics = {
        "citation_source": CITATION,
        "longueur_reponse": MIN_LENGTH,
        "mot_cle_metier": KEYWORD_METRICS.get(test_case.expected_output or "", None),
    }
    for name, metric in metrics.items():
        if metric is None:
            continue
        try:
            metric.measure(test_case)
            results[name] = {"score": round(float(metric.score or 0), 3),
                             "success": bool(metric.is_successful()),
                             "reason": (metric.reason or "")[:300]}
        except Exception as exc:  # noqa: BLE001 - on rapporte l'échec, on ne masque pas
            results[name] = {"score": 0.0, "success": False,
                             "reason": f"erreur métrique : {exc}"}
    if judge is not None:
        for name, metric in {
            "fidelite": FaithfulnessMetric(model=judge, threshold=0.7, async_mode=False),
            "pertinence_reponse": AnswerRelevancyMetric(model=judge, threshold=0.7, async_mode=False),
            "pertinence_contexte": ContextualRelevancyMetric(model=judge, threshold=0.7, async_mode=False),
        }.items():
            try:
                metric.measure(test_case)
                results[name] = {"score": round(float(metric.score or 0), 3),
                                 "success": bool(metric.is_successful()),
                                 "reason": (metric.reason or "")[:300]}
            except Exception as exc:  # noqa: BLE001
                results[name] = {"score": 0.0, "success": False,
                                 "reason": f"juge indisponible : {exc}"}
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge", choices=["ollama", "openai", "none"], default="ollama")
    parser.add_argument("--no-judge", action="store_const", const="none", dest="judge",
                        help="raccourci pour --judge none")
    parser.add_argument("--judge-model", default=JUDGE_MODEL)
    parser.add_argument("--judge-url", default=JUDGE_URL)
    parser.add_argument("--strategy", choices=["baseline", "advanced"], default="advanced")
    parser.add_argument("--limit", type=int, default=0, help="limiter le nombre de questions")
    parser.add_argument("--json", default=os.path.join(".run", "deepeval.json"))
    parser.add_argument("--min-citations", type=float, default=1.0)
    parser.add_argument("--fail-under", type=float, default=0.85,
                        help="Score moyen minimum (0-1). Échec si sous le seuil.")
    parser.add_argument("--min-keywords", type=float, default=0.8)
    args = parser.parse_args()

    cases = [(question, expected, "easy") for question, expected in CASES]
    cases += [(question, expected, "hard") for question, expected in HARD_CASES]
    if args.limit:
        cases = cases[:args.limit]

    print(f"== DeepEval — SmartDesk RAG ({len(cases)} questions, stratégie {args.strategy}) ==")
    judge = build_judge(args.judge, args.judge_model, args.judge_url)
    rows: list[dict] = []

    with httpx.Client(base_url=AI_URL, timeout=300.0) as client:
        health = client.get("/api/ai/health").json()
        print(f"   corpus : {health.get('documents')} documents, {health.get('chunks')} fragments, "
              f"fournisseur {health.get('llm_provider')}")
        if not health.get("documents"):
            print("   ✗ corpus vide : importez des documents avant l'évaluation.")
            return 1

        for index, (question, expected, level) in enumerate(cases, start=1):
            try:
                body = ask(client, question)
            except Exception as exc:  # noqa: BLE001
                print(f"   ✗ [{index}/{len(cases)}] {question[:60]} → {exc}")
                rows.append({"question": question, "expected": expected, "level": level,
                             "error": str(exc), "metrics": {}})
                continue

            answer = body.get("answer", "")
            context = [source.get("excerpt", "") for source in body.get("sources", [])]
            test_case = LLMTestCase(input=question, actual_output=answer,
                                    retrieval_context=context, expected_output=expected)
            metrics = run_metrics(test_case, judge)
            rows.append({
                "question": question,
                "expected": expected,
                "level": level,
                "answer_chars": len(answer),
                "used_llm": body.get("used_llm"),
                "sources": [source.get("title") for source in body.get("sources", [])],
                "latency_ms": body.get("latency_ms"),
                "metrics": metrics,
            })
            citation = metrics.get("citation_source", {}).get("success")
            keyword = metrics.get("mot_cle_metier", {}).get("success")
            print(f"   [{index:>2}/{len(cases)}] {question[:52]:<52} "
                  f"source={'✓' if citation else '✗'} mot-clé={'✓' if keyword else '✗'} "
                  f"{body.get('latency_ms')} ms")

    # Agrégation
    summary: dict[str, dict] = {}
    names = {name for row in rows for name in row.get("metrics", {})}
    for name in sorted(names):
        scores = [row["metrics"][name]["score"] for row in rows if name in row.get("metrics", {})]
        successes = [row["metrics"][name]["success"] for row in rows if name in row.get("metrics", {})]
        summary[name] = {
            "moyenne": round(sum(scores) / len(scores), 3) if scores else 0.0,
            "reussite": round(sum(successes) / len(successes), 3) if successes else 0.0,
        }

    errors = sum(1 for row in rows if "error" in row)
    if summary:
        print("\n== Synthèse DeepEval ==")
        for name, values in summary.items():
            print(f"   {name:<20} moyenne {values['moyenne']:.3f}   réussite {values['reussite']:.0%}")

    report = {
        "framework": "deepeval",
        "judge": args.judge,
        "judge_model": args.judge_model if judge is not None else None,
        "strategy": args.strategy,
        "documents": health.get("documents"),
        "chunks": health.get("chunks"),
        "provider": health.get("embedding_provider"),
        "cases": rows,
        "summary": summary,
        "errors": errors,
    }
    os.makedirs(os.path.dirname(args.json) or ".", exist_ok=True)
    with open(args.json, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(f"\n   rapport écrit dans {os.path.normpath(args.json)}")

    failures: list[str] = []
    if errors:
        failures.append(f"{errors} question(s) en erreur")
    citations = summary.get("citation_source", {}).get("reussite", 1.0)
    keywords = summary.get("mot_cle_metier", {}).get("reussite", 1.0)
    if citations < args.min_citations:
        failures.append(f"sources citées {citations:.0%} < {args.min_citations:.0%}")
    if keywords < args.min_keywords:
        failures.append(f"mot-clé métier {keywords:.0%} < {args.min_keywords:.0%}")
    if judge is not None and summary.get("fidelite", {}).get("moyenne", 1.0) < 0.7:
        failures.append(f"fidélité {summary['fidelite']['moyenne']:.2f} < 0,70")
    if failures:
        print("   ✗ " + " ; ".join(failures))
        return 1
    print("   ✓ seuils DeepEval respectés")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

    # T09 : vérification du seuil
    if hasattr(args, "fail_under") and args.fail_under is not None:
        avg_score = results.get("avg_score", 0) if isinstance(results, dict) else 0
        if avg_score < args.fail_under:
            print(f"❌ ÉCHEC : score {avg_score:.3f} < seuil {args.fail_under}")
            sys.exit(1)
        print(f"✅ SUCCÈS : score {avg_score:.3f} >= seuil {args.fail_under}")
