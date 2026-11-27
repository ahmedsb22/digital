"""Pipeline RAG : ingestion, récupération vectorielle, RAG avancé et génération.

Stratégies disponibles :
- ``baseline`` : similarité vectorielle + fusion lexicale ;
- ``advanced`` : réécriture de la requête, récupération hybride (question
  originale + reformulée), puis reranking listwise par le LLM.
"""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from typing import Any, Iterator

from .chunking import chunk_text
from .config import settings
from .db import connection
from .embeddings import provider
from .llm import LLMUnavailable, llm
from .parsing import extract_text
from .query_rewriting import rewriter
from .reranker import lexical_rerank, reranker

log = logging.getLogger(__name__)

NO_CONTEXT_ANSWER = (
    "Je n'ai pas trouvé d'information suffisamment pertinente dans la base de connaissances "
    "pour répondre à cette question. Je vous invite à reformuler votre demande ou à créer un "
    "ticket afin qu'un agent du support prenne le relais."
)


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.7f}" for value in vector) + "]"


# Fournisseur pour lequel les embeddings stockés ont déjà été vérifiés.
_synced_provider: str | None = None


def reindex_embeddings(name: str) -> int:
    """Recalcule les embeddings des chunks quand le fournisseur actif a changé.

    Les vecteurs d'un fournisseur ne sont pas comparables à ceux d'un autre :
    si Ollama devient indisponible, le repli local produit un espace vectoriel
    différent et la recherche, filtrée par fournisseur, ne renvoie plus aucun
    chunk — l'assistant répond alors systématiquement qu'il n'a rien trouvé.
    On recalcule les vecteurs avec le fournisseur actif pour que le RAG reste
    utilisable ; les contenus et les métadonnées sont conservés.
    """
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM chunks WHERE provider = %s", (name,))
            if int(cur.fetchone()[0]) > 0:
                return 0
            cur.execute("SELECT id, content FROM chunks ORDER BY id")
            rows = cur.fetchall()
            if not rows:
                return 0

            batch_size = max(1, settings.embedding_batch_size)
            updated = 0
            for start in range(0, len(rows), batch_size):
                batch = rows[start:start + batch_size]
                vectors = provider.embed([content for _, content in batch])
                if len(vectors) != len(batch):
                    raise RuntimeError("Nombre d'embeddings incohérent avec le nombre de chunks")
                for (chunk_id, _), vector in zip(batch, vectors):
                    cur.execute(
                        "UPDATE chunks SET embedding = %s::vector, provider = %s WHERE id = %s",
                        (_vector_literal(vector), provider.name, chunk_id),
                    )
                    updated += 1
            cur.execute("UPDATE documents SET provider = %s", (provider.name,))
    log.info("Embeddings recalculés avec %s : %d chunks", provider.name, updated)
    return updated


def _ensure_embeddings() -> None:
    """Vérifie une seule fois par fournisseur que les chunks sont interrogeables."""
    global _synced_provider
    if _synced_provider == provider.name:
        return
    try:
        reindex_embeddings(provider.name)
    except Exception as exc:
        log.warning("Réindexation des embeddings impossible : %s", exc)
    _synced_provider = provider.name


def ingest(doc_id: str, title: str, category: str, filename: str,
           content_type: str | None, data: bytes) -> tuple[int, str]:
    text = extract_text(filename, content_type, data)
    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap_sentences)
    if not chunks:
        raise ValueError("Aucun texte exploitable n'a été trouvé dans le document")

    vectors = provider.embed([chunk.content for chunk in chunks])
    if len(vectors) != len(chunks):
        raise RuntimeError("Nombre d'embeddings incohérent avec le nombre de chunks")

    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chunks WHERE doc_id = %s", (doc_id,))
            cur.execute(
                """
                INSERT INTO documents (doc_id, title, category, filename, chunk_count, provider)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE
                    SET title = EXCLUDED.title,
                        category = EXCLUDED.category,
                        filename = EXCLUDED.filename,
                        chunk_count = EXCLUDED.chunk_count,
                        provider = EXCLUDED.provider
                """,
                (doc_id, title, category, filename, len(chunks), provider.name),
            )
            for chunk, vector in zip(chunks, vectors):
                cur.execute(
                    """
                    INSERT INTO chunks (doc_id, chunk_index, content, embedding, doc_title, category, provider)
                    VALUES (%s, %s, %s, %s::vector, %s, %s, %s)
                    """,
                    (doc_id, chunk.index, chunk.content, _vector_literal(vector), title, category, provider.name),
                )
    log.info("Document %s ingéré : %d chunks via %s", doc_id, len(chunks), provider.name)
    return len(chunks), provider.name


def search(query: str, top_k: int = settings.top_k, category: str | None = None) -> list[dict[str, Any]]:
    _ensure_embeddings()
    query_vector = provider.embed([query])[0]
    literal = _vector_literal(query_vector)

    sql = (
        "SELECT doc_id, doc_title, category, chunk_index, content, "
        "1 - (embedding <=> %s::vector) AS score "
        "FROM chunks WHERE provider = %s"
    )
    params: list[Any] = [literal, provider.name]
    if category:
        sql += " AND category = %s"
        params.append(category)
    sql += " ORDER BY embedding <=> %s::vector LIMIT %s"
    params.extend([literal, max(top_k * 4, top_k)])

    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    hits = []
    for row in rows:
        doc_id, title, cat, chunk_index, content, score = row
        hits.append({
            "doc_id": str(doc_id),
            "title": title,
            "category": cat,
            "chunk_index": chunk_index,
            "content": content,
            "score": float(score),
        })
    return hits


def rerank(query: str, hits: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    """Reranking lexical déterministe (compatibilité et repli)."""
    return lexical_rerank(query, hits, top_k)


def advanced_search(query: str, top_k: int | None = None, category: str | None = None,
                    strategy: str | None = None) -> dict[str, Any]:
    """Exécute le pipeline RAG demandé et renvoie les hits avec sa trace."""
    top_k = top_k or settings.top_k
    chosen = (strategy or settings.rag_strategy or "baseline").strip().lower()
    if chosen not in {"baseline", "advanced"}:
        chosen = "baseline"

    started = time.perf_counter()
    rewrite = None
    rewrite_ms = 0
    retrieval_query = query
    if chosen == "advanced" and settings.query_rewrite_enabled:
        rewrite = rewriter.rewrite(query)
        rewrite_ms = rewrite.latency_ms
        retrieval_query = rewrite.query or query

    retrieval_started = time.perf_counter()
    candidates = search(retrieval_query, top_k, category)
    if chosen == "advanced" and retrieval_query != query:
        # Sécurité de rappel : on conserve aussi les hits de la question brute.
        seen = {(hit["doc_id"], hit["chunk_index"]) for hit in candidates}
        for hit in search(query, top_k, category):
            key = (hit["doc_id"], hit["chunk_index"])
            if key not in seen:
                candidates.append(hit)
                seen.add(key)
    retrieval_ms = int((time.perf_counter() - retrieval_started) * 1000)

    rerank_started = time.perf_counter()
    hits = reranker.rerank(retrieval_query, candidates, top_k)
    rerank_ms = int((time.perf_counter() - rerank_started) * 1000)

    return {
        "request_id": str(uuid.uuid4()),
        "hits": hits,
        "strategy": chosen,
        "rewrite": rewrite.as_dict() if rewrite else None,
        "timings": {
            "rewrite_ms": rewrite_ms,
            "retrieval_ms": retrieval_ms,
            "rerank_ms": rerank_ms,
            "total_ms": int((time.perf_counter() - started) * 1000),
        },
    }


def _sources(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "doc_id": hit["doc_id"],
            "title": hit["title"],
            "category": hit["category"],
            "chunk_index": hit["chunk_index"],
            "score": round(hit["final_score"], 4),
            "excerpt": (hit["content"][:400] + "…") if len(hit["content"]) > 400 else hit["content"],
        }
        for hit in hits
    ]


def _ensure_citations(answer: str, sources: list[dict[str, Any]]) -> str:
    """Garantit qu'une réponse sourcée contient au moins un marqueur [S1]."""
    if not sources or re.search(r"\[S\d+\]", answer or ""):
        return answer
    references = " ".join(
        f"[S{index}] {source.get('title', 'document')}"
        for index, source in enumerate(sources[:3], start=1)
    )
    return f"{answer.rstrip()}\n\nSources : {references}"


def _build_context(hits: list[dict[str, Any]]) -> str:
    blocks = []
    for index, hit in enumerate(hits, start=1):
        blocks.append(
            f"[S{index}] Document : {hit['title']} (catégorie {hit['category']}, section {hit['chunk_index']})\n"
            f"{hit['content']}"
        )
    return "\n\n".join(blocks)


def answer_question(message: str, user_id: str = "anonymous", session_id: str | None = None,
                    strategy: str | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    outcome = advanced_search(message, settings.top_k, strategy=strategy)
    hits = outcome["hits"]
    sources = _sources(hits)

    used_llm = False
    if hits:
        try:
            answer = llm.answer(message, _build_context(hits))
            used_llm = True
        except LLMUnavailable:
            best = hits[0]
            answer = (
                f"D'après le document « {best['title']} » (source [S1]) :\n\n"
                f"{best['content'][:900]}\n\n"
                "Le modèle de génération est momentanément indisponible : voici l'extrait le plus pertinent."
            )
    else:
        answer = NO_CONTEXT_ANSWER

    answer = _ensure_citations(answer, sources)
    latency_ms = int((time.perf_counter() - started) * 1000)
    session = session_id or str(uuid.uuid4())
    _persist_exchange(session, user_id, message, answer, sources, latency_ms)

    return {
        "request_id": str(uuid.uuid4()),
        "session_id": session,
        "answer": answer,
        "sources": sources,
        "provider": provider.name,
        "model": llm.model,
        "latency_ms": latency_ms,
        "used_llm": used_llm,
        "grounded": bool(hits),
        "strategy": outcome["strategy"],
        "rewritten_query": (outcome["rewrite"] or {}).get("query"),
        "timings": outcome["timings"],
    }


def stream_answer_question(message: str, user_id: str = "anonymous",
                           session_id: str | None = None,
                           strategy: str | None = None) -> Iterator[dict[str, Any]]:
    """Variante streaming de ``answer_question``.

    Émet d'abord les sources (événement ``meta``), puis les tokens générés, enfin
    un événement ``done`` avec la réponse complète. L'historique est persisté une
    fois la génération terminée, exactement comme en mode non-streaming.
    """
    started = time.perf_counter()
    session = session_id or str(uuid.uuid4())
    outcome = advanced_search(message, settings.top_k, strategy=strategy)
    hits = outcome["hits"]
    sources = _sources(hits)

    yield {
        "type": "meta",
        "session_id": session,
        "sources": sources,
        "grounded": bool(hits),
        "strategy": outcome["strategy"],
        "rewritten_query": (outcome["rewrite"] or {}).get("query"),
        "timings": outcome["timings"],
    }

    answer = ""
    used_llm = False
    if hits:
        try:
            for token in llm.stream_answer(message, _build_context(hits)):
                used_llm = True
                answer += token
                yield {"type": "token", "text": token}
        except LLMUnavailable as exc:
            log.warning("Streaming interrompu : %s", exc)
            if not answer:
                best = hits[0]
                answer = (
                    f"D'après le document « {best['title']} » (source [S1]) :\n\n"
                    f"{best['content'][:900]}\n\n"
                    "Le modèle de génération est momentanément indisponible : voici l'extrait le plus pertinent."
                )
                yield {"type": "token", "text": answer}
            else:
                notice = "\n\n[génération interrompue : réponse partielle]"
                answer += notice
                yield {"type": "token", "text": notice}
    else:
        answer = NO_CONTEXT_ANSWER
        yield {"type": "token", "text": answer}

    if sources and not re.search(r"\[S\d+\]", answer or ""):
        references = " ".join(
            f"[S{index}] {source.get('title', 'document')}"
            for index, source in enumerate(sources[:3], start=1)
        )
        notice = f"\n\nSources : {references}"
        answer += notice
        yield {"type": "token", "text": notice}

    latency_ms = int((time.perf_counter() - started) * 1000)
    _persist_exchange(session, user_id, message, answer, sources, latency_ms)
    yield {
        "type": "done",
        "answer": answer,
        "session_id": session,
        "provider": provider.name,
        "model": llm.model,
        "latency_ms": latency_ms,
        "used_llm": used_llm,
        "grounded": bool(hits),
        "strategy": outcome["strategy"],
    }


def _persist_exchange(session_id: str, user_id: str, question: str,
                      answer: str, sources: list[dict[str, Any]], latency_ms: int) -> None:
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sessions (id, user_id, title) VALUES (%s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (session_id, user_id, question[:80]),
                )
                cur.execute(
                    "INSERT INTO chat_messages (session_id, role, content) VALUES (%s, %s, %s)",
                    (session_id, "user", question),
                )
                cur.execute(
                    "INSERT INTO chat_messages (session_id, role, content, sources, latency_ms) "
                    "VALUES (%s, %s, %s, %s::jsonb, %s)",
                    (session_id, "assistant", answer, json.dumps(sources, ensure_ascii=False), latency_ms),
                )
    except Exception as exc:
        log.warning("Historique de conversation non enregistré : %s", exc)


def conversation_messages(session_id: str) -> list[dict[str, Any]]:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT role, content, sources, created_at FROM chat_messages "
                "WHERE session_id = %s ORDER BY created_at ASC",
                (session_id,),
            )
            rows = cur.fetchall()
    return [
        {"role": role, "content": content, "sources": sources or None,
         "created_at": created_at.isoformat()}
        for role, content, sources, created_at in rows
    ]


def list_conversations(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.id, s.title, s.created_at, MAX(m.created_at) AS last_message_at,
                       COUNT(m.id) AS message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON m.session_id = s.id
                WHERE s.user_id = %s
                GROUP BY s.id, s.title, s.created_at
                ORDER BY COALESCE(MAX(m.created_at), s.created_at) DESC
                LIMIT %s
                """,
                (user_id, max(1, min(limit, 100))),
            )
            rows = cur.fetchall()
    return [
        {
            "id": str(session_id),
            "title": title,
            "created_at": created_at.isoformat(),
            "last_message_at": last_message_at.isoformat() if last_message_at else None,
            "message_count": int(count),
        }
        for session_id, title, created_at, last_message_at, count in rows
    ]


def delete_conversation(session_id: str, user_id: str) -> bool:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM chat_sessions WHERE id = %s::uuid AND user_id = %s RETURNING id",
                (session_id, user_id),
            )
            return cur.fetchone() is not None


def update_document_metadata(doc_id: str, title: str, category: str) -> bool:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE documents SET title = %s, category = %s WHERE doc_id = %s",
                (title, category, doc_id),
            )
            if cur.rowcount == 0:
                return False
            cur.execute(
                "UPDATE chunks SET title = %s, category = %s WHERE doc_id = %s",
                (title, category, doc_id),
            )
    return True


def suggest_for_ticket(title: str, description: str) -> dict[str, Any]:
    query = f"{title}. {description}".strip()
    candidates = search(query, settings.top_k)
    hits = rerank(query, candidates, 3)
    if not hits:
        return {
            "request_id": str(uuid.uuid4()),
            "suggestion": "Aucune procédure connue dans la base de connaissances. Une prise en charge par un agent est recommandée.",
            "sources": [],
            "provider": provider.name,
        }
    best = hits[0]
    steps = best["content"].strip()
    if len(steps) > 1000:
        steps = steps[:1000].rsplit(" ", 1)[0] + "…"
    return {
        "request_id": str(uuid.uuid4()),
        "suggestion": f"Piste proposée depuis « {best['title']} » :\n\n{steps}",
        "sources": _sources(hits),
        "provider": provider.name,
    }


def delete_document(doc_id: str) -> None:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chunks WHERE doc_id = %s", (doc_id,))
            cur.execute("DELETE FROM documents WHERE doc_id = %s", (doc_id,))


def stats() -> dict[str, Any]:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM documents")
            documents = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM chunks")
            chunks = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM chat_sessions")
            sessions = cur.fetchone()[0]
    return {
        "documents": documents,
        "chunks": chunks,
        "conversations": sessions,
        "provider": provider.name,
        "llm_model": llm.model,
    }
