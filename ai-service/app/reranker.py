"""Reranking (post-retrieval) des passages candidats.

Deux étages, du plus fiable au plus simple :
1. reranking listwise par le LLM (LLM-as-a-judge) : le modèle classe les
   candidats par utilité pour répondre à la question ;
2. repli lexical déterministe (similarité vectorielle + couverture des mots de
   la requête) si le LLM est indisponible ou renvoie un classement invalide.
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from typing import Any

from .config import settings
from .embeddings import tokenize
from .llm import llm

log = logging.getLogger(__name__)

RERANK_PROMPT = """Tu classes des extraits de procédures internes pour répondre à une question.
Classe-les du plus utile au moins utile. Un extrait est utile s'il contient
directement l'information demandée (paramètre, étape, condition), pas seulement
le même thème. Ignore les extraits hors sujet.
Réponds STRICTEMENT en JSON : {"ranking": [2, 1, 3]} avec les numéros fournis,
du meilleur au moins bon, sans texte autour."""


def lexical_rerank(query: str, hits: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    """Fusionne la similarité vectorielle et la couverture lexicale de la question."""
    query_tokens = set(tokenize(query))
    for hit in hits:
        if query_tokens:
            content_tokens = set(tokenize(hit["content"]))
            coverage = len(query_tokens & content_tokens) / len(query_tokens)
        else:
            coverage = 0.0
        hit["lexical_score"] = coverage
        hit["final_score"] = round(0.78 * hit["score"] + 0.22 * coverage, 4)
        hit["rerank_method"] = "lexical"

    ranked = [hit for hit in hits if hit["score"] >= settings.min_score]
    ranked.sort(key=lambda item: item["final_score"], reverse=True)
    return ranked[:top_k]


def hybrid_rerank(query: str, hits: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    """Reranking hybride : similarité vectorielle + BM25 + correspondance du titre.

    Déterministe et peu coûteux (aucun appel LLM), ce qui le rend utilisable sur
    un poste sans GPU. BM25 apporte la correspondance lexicale exacte que le
    bi-encodeur dilue, et le titre pénalise les passages hors sujet.
    """
    candidates = [hit for hit in hits if hit["score"] >= settings.min_score]
    if not candidates:
        return []

    query_tokens = tokenize(query)
    docs = [tokenize(hit["content"]) for hit in candidates]
    lengths = [len(doc) for doc in docs]
    avgdl = sum(lengths) / len(lengths) if lengths else 1.0
    df: Counter[str] = Counter()
    for doc in docs:
        df.update(set(doc))

    k1, b = 1.5, 0.75
    bm25: list[float] = []
    for doc in docs:
        frequencies = Counter(doc)
        score = 0.0
        for token in query_tokens:
            if token not in frequencies:
                continue
            idf = math.log(1 + (len(docs) - df[token] + 0.5) / (df[token] + 0.5))
            tf = frequencies[token]
            score += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * len(doc) / avgdl))
        bm25.append(score)

    max_bm25 = max(bm25) or 1.0
    vectors = [hit["score"] for hit in candidates]
    min_vector, max_vector = min(vectors), max(vectors)
    vector_range = (max_vector - min_vector) or 1.0
    query_set = set(query_tokens)

    ranked: list[dict[str, Any]] = []
    for hit, lexical, length in zip(candidates, bm25, lengths):
        title_tokens = set(tokenize(hit["title"]))
        title_coverage = len(query_set & title_tokens) / len(query_set) if query_set else 0.0
        vector_score = (hit["score"] - min_vector) / vector_range
        lexical_score = lexical / max_bm25
        hit = dict(hit)
        hit["bm25_score"] = round(lexical, 4)
        hit["title_score"] = round(title_coverage, 4)
        hit["final_score"] = round(
            0.55 * vector_score + 0.30 * lexical_score + 0.15 * title_coverage, 4
        )
        hit["rerank_method"] = "hybrid"
        ranked.append(hit)

    ranked.sort(key=lambda item: item["final_score"], reverse=True)
    return ranked[:top_k]


class LLMReranker:
    """Classe les candidats via la passerelle LLM, avec repli lexical."""

    def rerank(self, query: str, hits: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        if not settings.rerank_enabled or len(hits) <= 1:
            return lexical_rerank(query, hits, top_k)
        if settings.rerank_mode == "cross_encoder":
            return cross_encoder_rerank(query, hits, top_k)
        if settings.rerank_mode != "llm":
            return hybrid_rerank(query, hits, top_k)

        candidates = hits[:settings.rerank_candidates]
        try:
            order = self._llm_ranking(query, candidates)
        except Exception as exc:
            log.info("Reranking LLM indisponible (%s), repli lexical", exc)
            return lexical_rerank(query, hits, top_k)

        seen: list[int] = []
        for index in order:
            if 0 <= index < len(candidates) and index not in seen:
                seen.append(index)
        for index in range(len(candidates)):
            if index not in seen:
                seen.append(index)

        total = len(seen)
        ranked: list[dict[str, Any]] = []
        for position, index in enumerate(seen):
            hit = dict(candidates[index])
            llm_score = (total - position) / total
            hit["llm_rank"] = position + 1
            hit["final_score"] = round(
                0.7 * llm_score + 0.3 * max(0.0, min(1.0, hit["score"])), 4
            )
            hit["rerank_method"] = "llm"
            ranked.append(hit)

        ranked = [hit for hit in ranked if hit["score"] >= settings.min_score]
        return ranked[:top_k]

    def _llm_ranking(self, query: str, candidates: list[dict[str, Any]]) -> list[int]:
        lines = []
        for index, hit in enumerate(candidates, start=1):
            excerpt = re.sub(r"\s+", " ", hit["content"])[:320]
            lines.append(f"[{index}] {hit['title']} — {excerpt}")
        prompt = (
            f"Question : {query}\n\n"
            f"Extraits :\n" + "\n".join(lines) +
            "\n\nClassement JSON :"
        )
        data = llm.json_answer(
            "rerank", RERANK_PROMPT, prompt, temperature=0.0, max_tokens=100
        )
        ranking = data.get("ranking")
        if not isinstance(ranking, list) or not ranking:
            raise ValueError("classement absent")
        # Le modèle renvoie des numéros 1..n : conversion en index 0..n-1.
        return [int(item) - 1 for item in ranking]


reranker = LLMReranker()


def cross_encoder_rerank(query, hits, top_k):
    """Rerank par cross-encoder local, activé par RAG_RERANK_MODE=cross_encoder.

    Sur 4 Go de RAM le modèle (~90 Mo) n'est chargé qu'à la demande ; en cas
    d'échec (mémoire, dépendance absente) on retombe sur le rerank hybride.
    """
    import os
    try:
        from sentence_transformers import CrossEncoder
        name = os.getenv("CROSS_ENCODER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
        model = CrossEncoder(name, max_length=512)
        scores = model.predict([(query, h["content"][:1500]) for h in hits])
        ranked = []
        for hit, score in zip(hits, scores):
            hit = dict(hit)
            hit["ce_score"] = float(score)
            hit["final_score"] = round(float(score), 4)
            hit["rerank_method"] = "cross_encoder"
            ranked.append(hit)
        ranked.sort(key=lambda item: item["final_score"], reverse=True)
        return ranked[:top_k]
    except Exception as exc:
        log.warning("Cross-encoder indisponible (%s) : repli hybride", exc)
        return hybrid_rerank(query, hits, top_k)
