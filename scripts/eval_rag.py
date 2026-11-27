"""Évaluation du RAG du service IA : baseline vs Advanced RAG.

Mesure, pour chaque question :
  - hit@k : le document attendu figure-t-il dans les k premiers résultats ?
  - rang du premier résultat pertinent (pour le MRR)
  - précision@k : part de fragments issus du document attendu
  - latence de la recherche

Deux jeux de questions :
  - ``CASES`` : formulations proches des procédures (facile) ;
  - ``HARD_CASES`` : paraphrases, vocabulaire familier, sigles implicites.

Prérequis : service IA démarré et corpus indexé (scripts/run-local.sh).
Usage :
    .venv/Scripts/python.exe scripts/eval_rag.py
    .venv/Scripts/python.exe scripts/eval_rag.py --compare   # baseline vs advanced
    .venv/Scripts/python.exe scripts/eval_rag.py --chat      # évalue aussi la génération
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

import httpx

AI_URL = os.environ.get("AI_URL", "http://127.0.0.1:8000")
TOP_K = 5

# (question, titre du document attendu dans le corpus de démonstration)
CASES: list[tuple[str, str]] = [
    ("Comment se connecter au VPN de l'entreprise ?", "Connexion au VPN d'entreprise"),
    ("Le client VPN affiche une erreur d'authentification, que faire ?",
     "Connexion au VPN d'entreprise"),
    ("Ma messagerie Outlook ne reçoit plus les emails.", "Configuration de la messagerie Outlook"),
    ("Comment configurer mon compte Outlook sur un nouveau poste ?",
     "Configuration de la messagerie Outlook"),
    ("Comment installer une imprimante réseau et scanner un document ?",
     "Installation d'une imprimante et du scanner"),
    ("Je veux demander l'installation d'un logiciel métier.",
     "Demande d'installation de logiciels"),
    ("J'ai oublié mon mot de passe, comment le réinitialiser ?",
     "Procédure de réinitialisation du mot de passe"),
]

# Paraphrases et vocabulaire métier implicite : c'est là que la réécriture et
# le reranking doivent faire la différence.
HARD_CASES: list[tuple[str, str]] = [
    ("Je travaille depuis chez moi et les dossiers partagés du bureau sont inaccessibles.",
     "Connexion au VPN d'entreprise"),
    ("L'application Authenticator me réclame un code alors que je ne l'ai jamais configuré.",
     "Connexion au VPN d'entreprise"),
    ("Outlook reste bloqué sur « connexion au serveur » depuis mon nouveau PC.",
     "Configuration de la messagerie Outlook"),
    ("Je veux sortir un document en couleur mais la machine demande un code à quatre chiffres.",
     "Installation d'une imprimante et du scanner"),
    ("Est-ce que Teams est déjà autorisé et où puis-je le télécharger ?",
     "Demande d'installation de logiciels"),
    ("Mon compte est verrouillé après plusieurs essais, combien de temps dois-je attendre ?",
     "Procédure de réinitialisation du mot de passe"),
    ("Quel port sécurisé utiliser pour envoyer des courriels depuis une application maison ?",
     "Configuration de la messagerie Outlook"),
    ("Comment envoyer une facture papier directement dans ma boîte mail ?",
     "Installation d'une imprimante et du scanner"),
]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def evaluate_search(client: httpx.Client, question: str, expected: str,
                    strategy: str) -> dict:
    started = time.perf_counter()
    response = client.post("/api/ai/search",
                           json={"query": question, "top_k": TOP_K, "strategy": strategy})
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    response.raise_for_status()
    body = response.json()
    hits = body["hits"]
    titles = [hit["title"] for hit in hits]
    rank = next((index + 1 for index, title in enumerate(titles) if title == expected), None)
    relevant = sum(1 for title in titles if title == expected)
    return {
        "question": question,
        "expected": expected,
        "rank": rank,
        "top": titles,
        "precision": relevant / TOP_K,
        "latency_ms": elapsed_ms,
        "strategy": body.get("strategy"),
        "rewritten_query": body.get("rewritten_query"),
        "timings": body.get("timings"),
    }


def evaluate_chat(client: httpx.Client, question: str, expected: str) -> dict:
    started = time.perf_counter()
    response = client.post("/api/ai/chat", json={"message": question, "user_id": "eval-rag"})
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    response.raise_for_status()
    body = response.json()
    titles = [source["title"] for source in body.get("sources", [])]
    return {
        "question": question,
        "sources_ok": expected in titles,
        "answer_chars": len(body.get("answer", "")),
        "latency_ms": elapsed_ms,
    }


def summarize(results: list[dict], top_k: int = TOP_K) -> dict:
    hit_at_1 = sum(1 for r in results if r["rank"] == 1) / len(results)
    hit_at_5 = sum(1 for r in results if r["rank"] is not None) / len(results)
    mrr = statistics.mean(1 / r["rank"] if r["rank"] else 0 for r in results)
    precision = statistics.mean(r["precision"] for r in results)
    latencies = [r["latency_ms"] for r in results]
    p95 = statistics.quantiles(latencies, n=20)[-1] if len(latencies) > 1 else latencies[0]
    return {
        "hit_at_1": round(hit_at_1, 3),
        "hit_at_5": round(hit_at_5, 3),
        "mrr": round(mrr, 3),
        "precision_at_5": round(precision, 3),
        "latency_median_ms": round(statistics.median(latencies)),
        "latency_p95_ms": round(p95),
    }


def print_metrics(label: str, metrics: dict) -> None:
    print(f"   {label:<12} hit@1 {metrics['hit_at_1']:.0%}   hit@5 {metrics['hit_at_5']:.0%}   "
          f"MRR {metrics['mrr']:.3f}   précision@5 {metrics['precision_at_5']:.3f}   "
          f"médiane {metrics['latency_median_ms']} ms   p95 {metrics['latency_p95_ms']} ms")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chat", action="store_true", help="évalue aussi la génération LLM")
    parser.add_argument("--compare", action="store_true",
                        help="compare baseline et advanced sur les deux jeux de questions")
    parser.add_argument("--strategy", choices=["baseline", "advanced"], default="advanced")
    parser.add_argument("--min-recall", type=float, default=0.8,
                        help="seuil de hit@5 en dessous duquel le script échoue")
    args = parser.parse_args()

    print(f"== Évaluation RAG SmartDesk — {AI_URL} ==")
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", ".run"), exist_ok=True)
    with httpx.Client(base_url=AI_URL, timeout=300.0) as client:
        health = client.get("/api/ai/health").json()
        print(f"   corpus : {health.get('documents')} documents, {health.get('chunks')} fragments")
        if health.get("documents", 0) == 0:
            print("   ✗ corpus vide : importez des documents avant l'évaluation")
            return 1

        if not args.compare:
            results = [evaluate_search(client, question, expected, args.strategy)
                       for question, expected in CASES]
            print("\n   question                                         attendu                         rang  lat.")
            for result in results:
                rank = result["rank"] if result["rank"] else "-"
                print(f"   {result['question'][:48]:<48} {result['expected'][:30]:<30} {rank!s:<5} "
                      f"{result['latency_ms']} ms")
            metrics = summarize(results)
            print(f"\n== Résultats ({args.strategy}) ==")
            print_metrics(args.strategy, metrics)
            report = {
                "provider": health.get("embedding_provider"),
                "documents": health.get("documents"),
                "chunks": health.get("chunks"),
                **metrics,
                "cases": results,
            }
            if args.chat:
                print("\n== Génération (LLM) ==")
                chat_results = [evaluate_chat(client, question, expected)
                                for question, expected in CASES]
                grounded = sum(1 for r in chat_results if r["sources_ok"]) / len(chat_results)
                chat_latencies = [r["latency_ms"] for r in chat_results]
                print(f"   sources attendues présentes : {grounded:.0%}")
                print(f"   latence médiane            : {statistics.median(chat_latencies):.0f} ms")
                report["chat_sources_ok"] = round(grounded, 3)
                report["chat_latency_median_ms"] = round(statistics.median(chat_latencies))
            output = os.path.join(os.path.dirname(__file__), "..", ".run", "rag_eval.json")
            with open(output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
            print(f"\n   rapport écrit dans {os.path.normpath(output)}")
            if metrics["hit_at_5"] < args.min_recall:
                print(f"   ✗ rappel {metrics['hit_at_5']:.0%} inférieur au seuil "
                      f"{args.min_recall:.0%}")
                return 1
            print("   ✓ rappel conforme au seuil")
            return 0

        # --compare : baseline vs advanced sur le jeu facile et le jeu difficile.
        report: dict = {
            "provider": health.get("embedding_provider"),
            "documents": health.get("documents"),
            "chunks": health.get("chunks"),
            "sets": {},
        }
        for set_name, cases in (("easy", CASES), ("hard", HARD_CASES)):
            print(f"\n== Jeu {set_name} ({len(cases)} questions) ==")
            set_report: dict = {}
            for strategy in ("baseline", "advanced"):
                results = [evaluate_search(client, question, expected, strategy)
                           for question, expected in cases]
                metrics = summarize(results)
                set_report[strategy] = {"metrics": metrics, "cases": results}
                print_metrics(strategy, metrics)
                for result in results:
                    rank = result["rank"] if result["rank"] else "-"
                    rewritten = result.get("rewritten_query")
                    suffix = f"   ↳ {rewritten[:70]}" if rewritten else ""
                    print(f"      {result['question'][:52]:<52} rang {rank:<2}{suffix}")
            base, adv = set_report["baseline"]["metrics"], set_report["advanced"]["metrics"]
            print(f"   Δ advanced - baseline : hit@1 {adv['hit_at_1'] - base['hit_at_1']:+.0%}, "
                  f"hit@5 {adv['hit_at_5'] - base['hit_at_5']:+.0%}, "
                  f"MRR {adv['mrr'] - base['mrr']:+.3f}, "
                  f"précision {adv['precision_at_5'] - base['precision_at_5']:+.3f}")
            report["sets"][set_name] = set_report

        output = os.path.join(os.path.dirname(__file__), "..", ".run", "rag_eval.json")
        with open(output, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print(f"\n   rapport écrit dans {os.path.normpath(output)}")

        advanced_hard = report["sets"]["hard"]["advanced"]["metrics"]
        if advanced_hard["hit_at_5"] < args.min_recall:
            print(f"   ✗ rappel difficile {advanced_hard['hit_at_5']:.0%} sous le seuil "
                  f"{args.min_recall:.0%}")
            return 1
        print("   ✓ rappel difficile conforme au seuil")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
