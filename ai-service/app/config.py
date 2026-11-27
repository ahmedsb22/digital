"""Configuration du service IA, pilotée par variables d'environnement."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # Défaut de DÉVELOPPEMENT uniquement (base locale support/support_pass).
    # En production, fournir DATABASE_URL avec un mot de passe fort ; ne jamais
    # committer de secret dans le dépôt.
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql://support:support_pass@localhost:5432/ai_db"
    )
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    llm_model: str = os.getenv("LLM_MODEL", "qwen:latest")
    # Fournisseur de génération : ``auto`` (API si clé, sinon Ollama), ``ollama`` ou ``api``.
    llm_provider: str = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    # Endpoint compatible OpenAI : DeepInfra par défaut, Groq/OpenRouter/Mistral possible.
    # La clé n'est jamais écrite dans le code : elle vient de l'environnement (.env).
    llm_api_base: str = os.getenv("LLM_API_BASE", "https://api.deepinfra.com/v1/openai").strip()
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_api_model: str = os.getenv(
        "LLM_API_MODEL", "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"
    ).strip()
    llm_api_timeout_seconds: float = _float("LLM_API_TIMEOUT_SECONDS", 60.0)
    embed_model: str = os.getenv("EMBED_MODEL", "mxbai-embed-large")
    embed_dim: int = _int("EMBED_DIM", 1024)
    top_k: int = _int("TOP_K", 5)
    chunk_size: int = _int("CHUNK_SIZE", 700)
    chunk_overlap_sentences: int = _int("CHUNK_OVERLAP_SENTENCES", 1)
    min_score: float = _float("MIN_SCORE", 0.15)
    llm_timeout_seconds: float = _float("LLM_TIMEOUT_SECONDS", 180.0)
    embedding_batch_size: int = _int("EMBEDDING_BATCH_SIZE", 32)
    # Advanced RAG : réécriture de la requête (pre-retrieval) puis reranking (post-retrieval).
    rag_strategy: str = os.getenv("RAG_STRATEGY", "advanced").strip().lower()
    query_rewrite_enabled: bool = _bool("RAG_QUERY_REWRITE", True)
    rerank_enabled: bool = _bool("RAG_RERANK", True)
    rewrite_model: str = os.getenv("REWRITE_MODEL", os.getenv("LLM_MODEL", "qwen:latest"))
    rerank_model: str = os.getenv("RERANK_MODEL", os.getenv("LLM_MODEL", "qwen:latest"))
    # ``hybrid`` = BM25 + similarité + titre (rapide, CPU) ; ``llm`` = classement listwise.
    rerank_mode: str = os.getenv("RAG_RERANK_MODE", "hybrid").strip().lower()
    rewrite_timeout_seconds: float = _float("REWRITE_TIMEOUT_SECONDS", 60.0)
    rerank_timeout_seconds: float = _float("RERANK_TIMEOUT_SECONDS", 60.0)
    rerank_candidates: int = _int("RERANK_CANDIDATES", 10)
    service_name: str = "ai-assistant-service"
    tags: list[str] = field(default_factory=lambda: ["rag", "it-support", "pgvector"])


settings = Settings()
