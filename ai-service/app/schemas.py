"""Schémas Pydantic exposés par l'API du service IA."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    category: str | None = None
    strategy: Literal["baseline", "advanced"] | None = None


class Source(BaseModel):
    doc_id: str
    title: str
    category: str
    chunk_index: int
    score: float
    excerpt: str


class SearchResponse(BaseModel):
    request_id: str | None = None
    query: str
    provider: str
    latency_ms: int
    hits: list[Source]
    strategy: str = "baseline"
    rewritten_query: str | None = None
    timings: dict | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    user_id: str = Field(default="anonymous", max_length=100)
    session_id: str | None = None
    strategy: Literal["baseline", "advanced"] | None = None


class ChatResponse(BaseModel):
    request_id: str | None = None
    session_id: str
    answer: str
    sources: list[Source]
    provider: str
    model: str
    latency_ms: int
    used_llm: bool
    grounded: bool
    strategy: str = "baseline"
    rewritten_query: str | None = None
    timings: dict | None = None


class IngestResponse(BaseModel):
    doc_id: str
    title: str
    chunks: int
    provider: str


class SuggestRequest(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    description: str = Field(default="", max_length=8000)


class SuggestResponse(BaseModel):
    request_id: str | None = None
    suggestion: str
    sources: list[Source]
    provider: str


class MessageResponse(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    sources: list[Source] | None = None
    created_at: str


class ConversationSummary(BaseModel):
    id: str
    title: str | None = None
    created_at: str
    last_message_at: str | None = None
    message_count: int = 0


class DocumentMetadataRequest(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    category: str = Field(min_length=1, max_length=80)


class HealthResponse(BaseModel):
    status: str
    service: str
    database: bool
    llm: bool
    llm_model: str
    llm_provider: str = ""
    embedding_provider: str
    documents: int
    chunks: int
