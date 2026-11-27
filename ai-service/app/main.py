"""API du service IA : ingestion, recherche et assistant RAG."""
from __future__ import annotations

import json
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from . import rag
from .config import settings
from .db import database_ready, init_schema
from .embeddings import provider
from .llm import llm
from .schemas import (
    ChatRequest,
    ChatResponse,
    ConversationSummary,
    DocumentMetadataRequest,
    HealthResponse,
    IngestResponse,
    MessageResponse,
    SearchRequest,
    SearchResponse,
    SuggestRequest,
    SuggestResponse,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
log = logging.getLogger("ai-service")

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_schema()
    except Exception as exc:
        log.error("Initialisation du schéma impossible : %s", exc)
    try:
        from .db import run_governance_migration
        run_governance_migration()
    except Exception as exc:
        log.warning("Migration gouvernance ignorée : %s", exc)
    log.info("Service IA prêt (embeddings=%s, llm=%s)", provider.name, llm.name)
    yield


app = FastAPI(
    title="SmartDesk AI Assistant",
    description="Assistant RAG pour le support IT (pgvector + Ollama)",
    version="1.0.0",
    lifespan=lifespan,
)

# Metriques Prometheus exposees sur /metrics (scrapees par Prometheus)
from prometheus_fastapi_instrumentator import Instrumentator

Instrumentator().instrument(app).expose(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
def root() -> dict:
    """Page d'accueil JSON : évite un « Not Found » brut sur http://localhost:8000/."""
    return {
        "service": settings.service_name,
        "status": "ok",
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/api/ai/health",
        "metrics": "/metrics",
    }


@app.get("/api/ai/health", response_model=HealthResponse)
def health() -> HealthResponse:
    db_ok = database_ready()
    counts = {"documents": 0, "chunks": 0}
    if db_ok:
        try:
            counts = rag.stats()
        except Exception:
            db_ok = False
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.service_name,
        database=db_ok,
        llm=llm.available(),
        llm_model=llm.model,
        llm_provider=llm.name,
        embedding_provider=provider.name,
        documents=counts.get("documents", 0),
        chunks=counts.get("chunks", 0),
    )


@app.get("/health", include_in_schema=False)
def health_alias() -> HealthResponse:
    """Alias court utilisé par les scripts de supervision."""
    return health()


@app.post("/api/ai/ingest", response_model=IngestResponse)
async def ingest(
    file: UploadFile = File(...),
    doc_id: str = Form(...),
    title: str = Form(...),
    category: str = Form("GENERAL"),
) -> IngestResponse:
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (20 Mo maximum)")
    try:
        chunks, used_provider = rag.ingest(doc_id, title, category, file.filename or "document",
                                           file.content_type, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        log.exception("Erreur d'ingestion")
        raise HTTPException(status_code=500, detail=f"Ingestion impossible : {exc}") from exc
    return IngestResponse(doc_id=doc_id, title=title, chunks=chunks, provider=used_provider)


@app.post("/api/ai/search", response_model=SearchResponse)
def search(request: SearchRequest) -> SearchResponse:
    import time

    started = time.perf_counter()
    try:
        outcome = rag.advanced_search(
            request.query, request.top_k, request.category, request.strategy
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Recherche indisponible : {exc}") from exc
    return SearchResponse(
        query=request.query,
        provider=provider.name,
        latency_ms=int((time.perf_counter() - started) * 1000),
        hits=rag._sources(outcome["hits"]),
        strategy=outcome["strategy"],
        rewritten_query=(outcome["rewrite"] or {}).get("query"),
        timings=outcome["timings"],
    )


@app.post("/api/ai/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = rag.answer_question(
            request.message, request.user_id, request.session_id, request.strategy
        )
    except Exception as exc:
        log.exception("Erreur pendant la génération")
        raise HTTPException(status_code=503, detail=f"Assistant indisponible : {exc}") from exc
    return ChatResponse(**result)


@app.post("/api/ai/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Assistant RAG en streaming (Server-Sent Events).

    Événements : ``meta`` (sources), ``token`` (fragments de réponse), ``done``
    (réponse complète et métriques). Le contrat JSON de ``/api/ai/chat`` reste
    inchangé pour les clients existants.
    """

    def events():
        try:
            for event in rag.stream_answer_question(
                request.message, request.user_id, request.session_id, request.strategy
            ):
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            log.exception("Erreur pendant la génération en streaming")
            payload = {"type": "error", "detail": f"Assistant indisponible : {exc}"}
            yield f"event: error\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.post("/api/ai/tickets/suggest", response_model=SuggestResponse)
def suggest(request: SuggestRequest) -> SuggestResponse:
    try:
        result = rag.suggest_for_ticket(request.title, request.description)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Suggestion indisponible : {exc}") from exc
    return SuggestResponse(**result)


@app.get("/api/ai/conversations", response_model=list[ConversationSummary])
def conversations(user_id: str, limit: int = 50) -> list[ConversationSummary]:
    return [ConversationSummary(**item) for item in rag.list_conversations(user_id, limit)]


@app.delete("/api/ai/conversations/{session_id}", status_code=204, response_class=Response)
def delete_conversation(session_id: str, user_id: str) -> Response:
    if not rag.delete_conversation(session_id, user_id):
        raise HTTPException(status_code=404, detail="Conversation introuvable")
    return Response(status_code=204)


@app.get("/api/ai/conversations/{session_id}/messages", response_model=list[MessageResponse])
def messages(session_id: str) -> list[MessageResponse]:
    return [MessageResponse(**message) for message in rag.conversation_messages(session_id)]


@app.patch("/api/ai/documents/{doc_id}", status_code=204, response_class=Response)
def update_document_metadata(doc_id: str, request: DocumentMetadataRequest) -> Response:
    if not rag.update_document_metadata(doc_id, request.title, request.category):
        raise HTTPException(status_code=404, detail="Document introuvable")
    return Response(status_code=204)


@app.delete("/api/ai/documents/{doc_id}", status_code=204, response_class=Response)
def delete_document(doc_id: str) -> Response:
    rag.delete_document(doc_id)
    return Response(status_code=204)


@app.get("/api/ai/stats")
def service_stats() -> dict:
    return rag.stats()

# --- IA Agentique (Function Calling) ---
from .chat_agent import router as agent_router
app.include_router(agent_router, prefix="/api/ai", tags=["Agent"])

# --- T07 : feedback utilisateur ---
from pydantic import BaseModel, Field
class FeedbackRequest(BaseModel):
    request_id: str = Field(..., max_length=36)
    rating: int = Field(..., ge=-1, le=1)
    comment: str | None = Field(None, max_length=500)
    user_id: str = Field(default="anonymous", max_length=100)
    session_id: str | None = None

@app.post("/api/ai/feedback", status_code=201)
def submit_feedback(req: FeedbackRequest):
    from .db import connection
    session_id = req.session_id or None
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO feedback (request_id, session_id, user_id, rating, comment)
                    VALUES (%s::uuid, %s::uuid, %s, %s, %s)
                    ON CONFLICT (request_id, user_id) DO UPDATE
                    SET rating = EXCLUDED.rating, comment = EXCLUDED.comment
                """, (req.request_id, session_id, req.user_id, req.rating, req.comment))
        return {"status": "ok", "request_id": req.request_id}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Feedback impossible : {exc}")


# --- T17 : classifieur ML (suggestion confirmée par l'humain) ---
from pydantic import BaseModel as _BM
class ClassifyRequest(_BM):
    subject: str = ""
    description: str = ""

@app.post("/api/ai/classify")
def classify_ticket(req: ClassifyRequest):
    import joblib, pathlib, json
    model_path = pathlib.Path("../models/champion.joblib")
    if not model_path.exists():
        model_path = pathlib.Path("models/champion.joblib")
    if not model_path.exists():
        raise HTTPException(503, "Aucun modèle champion entraîné")
    model = joblib.load(model_path)
    text = f"{req.subject} {req.description}".strip()
    category = str(model.predict([text])[0])
    conf = None
    try:
        conf = float(max(model.predict_proba([text])[0]))
    except Exception:
        pass
    return {"category": category, "confidence": conf,
            "requires_human_validation": True, "source": "ml:champion"}
