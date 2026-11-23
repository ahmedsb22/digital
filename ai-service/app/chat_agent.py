"""Agent conversationnel avec function calling (Ollama).

Le LLM choisit un outil, le service exécute réellement l'action, puis le
résultat est renvoyé au LLM pour formuler la réponse finale. La boucle est
bornée et une action réussie produit toujours une réponse, même si le petit
modèle échoue à reformuler.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .config import settings
from .tools import AVAILABLE_TOOLS, CATEGORIES, PRIORITIES, TOOL_FUNCTIONS

router = APIRouter()
log = logging.getLogger("ai-service.agent")

# Modèle dédié à l'agent : doit exposer la capacité "tools".
AGENT_MODEL = os.getenv("AGENT_MODEL", "qwen2.5-coder:1.5b")
MAX_TOOL_ROUNDS = 3

SYSTEM_PROMPT = (
    "Tu es un assistant IT pour la plateforme SmartDesk. Tu peux répondre "
    "directement OU exécuter une action avec les outils fournis. Pour créer un "
    "ticket, tu DOIS utiliser l'appel d'outil natif create_ticket, avec les "
    "arguments title, description, priority et category. Ne recopie jamais un "
    "objet JSON dans le texte et n'utilise pas de valeurs nil. Si tu utilises un "
    "outil, attends son résultat avant de répondre à l'utilisateur. N'invente "
    "jamais une référence de ticket : utilise uniquement le résultat de l'outil. "
    "Réponds en français, de façon concise."
)


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def _malformed_text_call(text: str) -> dict | None:
    """Récupère un appel create_ticket émis sous une forme non JSON.

    qwen2.5-coder:1.5b produit parfois ``{"name": "create_ticket",
    "arguments": {<nil> <nil> ["titre", "description", "URGENT"]}}``.
    On récupère alors les chaînes de la liste positionnelle. Ce repli ne
    s'applique qu'à create_ticket et reste borné aux champs connus.
    """
    if "create_ticket" not in text or '"arguments"' not in text:
        return None
    match = re.search(r'"arguments"\s*:\s*\{.*?\[(.*?)\]', text, re.S)
    if not match:
        return None
    values = re.findall(r'"([^"]*)"', match.group(1))
    if len(values) < 2:
        return None
    arguments: dict[str, str] = {"title": values[0], "description": values[1]}
    for value in values[2:]:
        upper = value.strip().upper()
        if upper in PRIORITIES:
            arguments["priority"] = upper
        elif upper in CATEGORIES:
            arguments["category"] = upper
    return {"function": {"name": "create_ticket", "arguments": arguments}}


def _text_tool_call(content: str) -> dict | None:
    """Certains petits modèles renvoient l'appel d'outil en texte JSON.

    On accepte ce format en secours : ``{"name": ..., "arguments": {...}}``
    éventuellement entouré de balises <tool_call> ou d'un bloc Markdown.
    """
    text = (content or "").strip()
    if not text:
        return None
    if "<tool_call>" in text:
        text = text.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0].strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return _malformed_text_call(text)
    if not isinstance(payload, dict) or "name" not in payload:
        return None
    arguments = payload.get("arguments", {})
    return {
        "function": {
            "name": payload["name"],
            "arguments": arguments if isinstance(arguments, dict) else {},
        }
    }


def _normalise_calls(calls: list) -> list[dict]:
    """Uniformise les appels natifs et textuels : arguments = objet JSON."""
    normalised: list[dict] = []
    for call in calls:
        function = call.get("function") or {}
        name = function.get("name")
        arguments = function.get("arguments", {})
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except (TypeError, ValueError):
                arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        normalised.append(
            {"function": {"name": name, "arguments": arguments}}
        )
    return normalised


async def _ollama_chat(client: httpx.AsyncClient, messages: list[dict]) -> dict:
    response = await client.post(
        f"{settings.ollama_url.rstrip('/')}/api/chat",
        json={
            "model": AGENT_MODEL,
            "messages": messages,
            "tools": AVAILABLE_TOOLS,
            "stream": False,
            "options": {"temperature": 0},
        },
    )
    response.raise_for_status()
    return response.json().get("message", {})


def _payload(actions: list[dict], answer: str) -> dict:
    return {
        "answer": answer,
        "action_taken": actions[-1]["tool"] if actions else None,
        "actions": actions,
        "tool_result": actions[-1]["result"] if actions else None,
        "model": AGENT_MODEL,
    }


@router.post("/agent/chat")
async def agent_chat(request: AgentChatRequest) -> dict:
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": request.message},
    ]
    actions: list[dict] = []

    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
            message = await _ollama_chat(client, messages)

            fallback_used = False
            for _ in range(MAX_TOOL_ROUNDS):
                tool_calls = _normalise_calls(message.get("tool_calls") or [])
                if not tool_calls and not fallback_used:
                    text_call = _text_tool_call(message.get("content", ""))
                    if text_call:
                        tool_calls = [text_call]
                        fallback_used = True
                        message = {**message, "content": ""}
                if not tool_calls:
                    break

                messages.append(
                    {
                        "role": "assistant",
                        "content": message.get("content") or "",
                        "tool_calls": tool_calls,
                    }
                )

                for call in tool_calls:
                    function = call.get("function") or {}
                    name = function.get("name")
                    if name not in TOOL_FUNCTIONS:
                        result = f"❌ Outil inconnu : {name}"
                    else:
                        args = function.get("arguments") or {}
                        try:
                            result = await asyncio.to_thread(
                                TOOL_FUNCTIONS[name], **args
                            )
                        except Exception as exc:  # argument invalide, erreur HTTP, etc.
                            log.exception("Échec de l'outil %s", name)
                            result = f"❌ ÉCHEC de l'outil {name} : {exc}"

                    actions.append({"tool": name, "result": result})
                    messages.append(
                        {"role": "tool", "content": result, "tool_name": name}
                    )

                try:
                    message = await _ollama_chat(client, messages)
                except httpx.HTTPStatusError as exc:
                    if actions:
                        log.warning(
                            "Reformulation LLM impossible après action (%s) : %s",
                            exc.response.status_code,
                            exc.response.text[:300],
                        )
                        return _payload(
                            actions,
                            f"J'ai exécuté {actions[-1]['tool']}. "
                            f"{actions[-1]['result']}",
                        )
                    raise

            answer = message.get("content", "") or ""
            # Un échec d'outil ne doit jamais être présenté comme un succès par
            # le modèle : le résultat déterministe est prioritaire.
            if actions and str(actions[-1]["result"]).startswith("❌"):
                answer = actions[-1]["result"]
            # Si le modèle répète l'appel au lieu de conclure, on répond au
            # moins avec le résultat réel de l'action (pas de second ticket).
            elif actions and (not answer or _text_tool_call(answer)):
                answer = (
                    f"J'ai exécuté {actions[-1]['tool']}. {actions[-1]['result']}"
                )

            return _payload(actions, answer)
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500]
        raise HTTPException(
            status_code=502,
            detail=f"Ollama a refusé la requête ({exc.response.status_code}) : {detail}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Ollama injoignable sur {settings.ollama_url} : {exc}",
        ) from exc
