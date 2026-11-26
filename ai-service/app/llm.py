"""Génération de réponses via la passerelle LLM (`llm_gateway`).

L'API publique reste volontairement stable (`answer`, `stream_answer`, `model`,
`name`, `available`) pour ne pas casser le RAG, la réécriture et le rerank.
"""
from __future__ import annotations

import logging
from typing import Any, Iterator

from .config import settings
from .llm_gateway import (
    Completion,
    LLMGateway,
    LLMUnavailable,
    build_gateway,
    load_json_object,
)

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu es l'assistant support informatique de SmartDesk. Tu réponds en français, "
    "de façon claire, structurée et professionnelle. Tu t'appuies EXCLUSIVEMENT sur le "
    "contexte fourni, qui provient de la base de connaissances interne. "
    "Si le contexte ne contient pas la réponse, dis-le explicitement et propose de créer un ticket. "
    "N'invente jamais de procédure, de paramètre ou d'URL. Cite les passages utilisés sous la forme [S1], [S2]."
)


def _user_prompt(question: str, context: str) -> str:
    return (
        f"Contexte issu de la base de connaissances :\n{context}\n\n"
        f"Question du collaborateur : {question}\n\n"
        "Réponse (uniquement à partir du contexte, avec les références [S1], [S2]…) :"
    )


def _messages(question: str, context: str) -> list[dict[str, Any]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(question, context)},
    ]


class LLMClient:
    """Façade historique au-dessus de la passerelle."""

    def __init__(self, gateway: LLMGateway | None = None):
        self.gateway = gateway or build_gateway()

    @property
    def name(self) -> str:
        return self.gateway.primary_name

    @property
    def model(self) -> str:
        if self.gateway.providers:
            return self.gateway.primary_model
        return settings.llm_api_model or settings.llm_model

    def available(self) -> bool:
        return self.gateway.available()

    def breaker_states(self) -> dict[str, str]:
        return self.gateway.breaker_states()

    def answer_meta(self, question: str, context: str) -> Completion:
        return self.gateway.complete(
            "default", _messages(question, context), temperature=0.2, max_tokens=450
        )

    def answer(self, question: str, context: str) -> str:
        return self.answer_meta(question, context).text

    def stream_answer_meta(self, question: str, context: str
                           ) -> tuple[Iterator[str], dict[str, Any]]:
        return self.gateway.stream(
            "default", _messages(question, context), temperature=0.2, max_tokens=450
        )

    def stream_answer(self, question: str, context: str) -> Iterator[str]:
        iterator, _ = self.stream_answer_meta(question, context)
        yield from iterator

    def json_answer(self, role: str, system: str, user: str, *,
                    temperature: float = 0.0, max_tokens: int = 220) -> dict[str, Any]:
        completion = self.gateway.complete(
            role,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        return load_json_object(completion.text)

    def chat_with_tools(self, role: str, messages: list[dict[str, Any]],
                        tools: list[dict[str, Any]], *,
                        temperature: float = 0.0,
                        max_tokens: int = 400) -> Completion:
        return self.gateway.complete(
            role, messages, temperature=temperature, max_tokens=max_tokens, tools=tools
        )


llm = LLMClient()
