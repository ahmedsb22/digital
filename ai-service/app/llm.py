"""Génération de réponses : API compatible OpenAI (clé gratuite) avec repli Ollama.

Deux fournisseurs sont possibles, sans changer le reste du pipeline :
- ``ollama`` (par défaut) : modèle local ``qwen:latest`` ;
- ``api`` : endpoint compatible OpenAI (Groq, OpenRouter, Mistral, Gemini en mode
  compatible…) configuré par ``LLM_API_KEY`` / ``LLM_API_BASE`` / ``LLM_API_MODEL``.

Avec ``LLM_PROVIDER=auto`` (défaut) et une clé renseignée, l'API distante est
essayée en premier, puis Ollama sert de repli si l'appel échoue.
"""
from __future__ import annotations

import json
import logging
from typing import Iterator

import httpx

from .config import settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu es l'assistant support informatique de SmartDesk. Tu réponds en français, "
    "de façon claire, structurée et professionnelle. Tu t'appuies EXCLUSIVEMENT sur le "
    "contexte fourni, qui provient de la base de connaissances interne. "
    "Si le contexte ne contient pas la réponse, dis-le explicitement et propose de créer un ticket. "
    "N'invente jamais de procédure, de paramètre ou d'URL. Cite les passages utilisés sous la forme [S1], [S2]."
)


class LLMUnavailable(RuntimeError):
    pass


def _user_prompt(question: str, context: str) -> str:
    return (
        f"Contexte issu de la base de connaissances :\n{context}\n\n"
        f"Question du collaborateur : {question}\n\n"
        "Réponse (uniquement à partir du contexte, avec les références [S1], [S2]…) :"
    )


class OllamaChat:
    def __init__(self, model: str = settings.llm_model, base_url: str = settings.ollama_url):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.name = f"ollama:{model}"

    def available(self) -> bool:
        try:
            with httpx.Client(timeout=3.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    def answer(self, question: str, context: str) -> str:
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(question, context)},
            ],
            "options": {"temperature": 0.2, "num_predict": 450, "top_p": 0.9},
        }
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
                content = (body.get("message") or {}).get("content", "").strip()
                if not content:
                    raise LLMUnavailable("Réponse vide du modèle")
                return content
        except Exception as exc:
            log.warning("Génération LLM impossible : %s", exc)
            raise LLMUnavailable(str(exc)) from exc

    def stream_answer(self, question: str, context: str) -> Iterator[str]:
        """Génère la réponse token par token (NDJSON d'Ollama)."""
        payload = {
            "model": self.model,
            "stream": True,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(question, context)},
            ],
            "options": {"temperature": 0.2, "num_predict": 450, "top_p": 0.9},
        }
        emitted = False
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        body = json.loads(line)
                        piece = (body.get("message") or {}).get("content") or ""
                        if piece:
                            emitted = True
                            yield piece
                        if body.get("done"):
                            break
            if not emitted:
                raise LLMUnavailable("Réponse vide du modèle")
        except Exception as exc:
            log.warning("Génération LLM en streaming impossible : %s", exc)
            raise LLMUnavailable(str(exc)) from exc


class OpenAICompatibleChat:
    """Endpoint `/chat/completions` compatible OpenAI (Groq, OpenRouter, Mistral…)."""

    def __init__(self, base_url: str = settings.llm_api_base,
                 api_key: str = settings.llm_api_key,
                 model: str = settings.llm_api_model):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.name = f"api:{model}"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def available(self) -> bool:
        if not self.api_key:
            return False
        try:
            with httpx.Client(timeout=4.0) as client:
                response = client.get(f"{self.base_url}/models", headers=self._headers())
                return response.status_code < 400
        except Exception:
            return False

    def answer(self, question: str, context: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 450,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(question, context)},
            ],
        }
        try:
            with httpx.Client(timeout=settings.llm_api_timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions", headers=self._headers(), json=payload
                )
                response.raise_for_status()
                body = response.json()
                content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content", "")
                content = (content or "").strip()
                if not content:
                    raise LLMUnavailable("Réponse vide de l'API")
                return content
        except Exception as exc:
            log.warning("Génération via API impossible : %s", exc)
            raise LLMUnavailable(str(exc)) from exc

    def stream_answer(self, question: str, context: str) -> Iterator[str]:
        """Génère la réponse token par token (SSE compatible OpenAI)."""
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 450,
            "stream": True,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(question, context)},
            ],
        }
        emitted = False
        try:
            with httpx.Client(timeout=settings.llm_api_timeout_seconds) as client:
                with client.stream("POST", f"{self.base_url}/chat/completions",
                                   headers=self._headers(), json=payload) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        body = json.loads(data)
                        choices = body.get("choices") or [{}]
                        piece = ((choices[0].get("delta") or {}).get("content")) or ""
                        if piece:
                            emitted = True
                            yield piece
            if not emitted:
                raise LLMUnavailable("Réponse vide de l'API")
        except Exception as exc:
            log.warning("Génération via API en streaming impossible : %s", exc)
            raise LLMUnavailable(str(exc)) from exc


class LLMClient:
    """Choisit l'API distante si elle est configurée, sinon Ollama."""

    def __init__(self) -> None:
        self.ollama = OllamaChat()
        self.api: OpenAICompatibleChat | None = None
        if settings.llm_provider in {"auto", "api"} and settings.llm_api_key:
            self.api = OpenAICompatibleChat()

    @property
    def model(self) -> str:
        return self.api.model if self.api else self.ollama.model

    @property
    def name(self) -> str:
        return self.api.name if self.api else self.ollama.name

    def available(self) -> bool:
        if self.api and self.api.available():
            return True
        return self.ollama.available()

    def answer(self, question: str, context: str) -> str:
        if self.api is not None:
            try:
                return self.api.answer(question, context)
            except LLMUnavailable as exc:
                log.warning("API LLM indisponible (%s), repli sur Ollama", exc)
        return self.ollama.answer(question, context)

    def stream_answer(self, question: str, context: str) -> Iterator[str]:
        """Streaming avec repli : l'API distante d'abord, Ollama si elle échoue
        avant le premier token (si des tokens sont déjà partis, on termine proprement)."""
        if self.api is not None:
            emitted = False
            try:
                for token in self.api.stream_answer(question, context):
                    emitted = True
                    yield token
                return
            except LLMUnavailable as exc:
                if emitted:
                    raise
                log.warning("Streaming API indisponible (%s), repli sur Ollama", exc)
        yield from self.ollama.stream_answer(question, context)


llm = LLMClient()
