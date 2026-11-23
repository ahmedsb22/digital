"""Outils exécutables par l'agent IA.

Les appels vont directement au ticket-service (réseau interne Docker), avec les
en-têtes d'identité que le gateway propagerait normalement. Cela évite de faire
transiter un jeton utilisateur dans l'agent.
"""
from __future__ import annotations

import os
import re

import httpx

TICKET_SERVICE_URL = os.getenv("TICKET_SERVICE_URL", "http://localhost:8082").rstrip("/")
# Identité technique stable de l'assistant (UUID valide exigé par ticket-service).
AI_ACTOR_ID = os.getenv("AI_ACTOR_ID", "00000000-0000-0000-0000-000000000001")
AI_ACTOR_EMAIL = os.getenv("AI_ACTOR_EMAIL", "assistant@smartdesk.local")
AI_ACTOR_NAME = os.getenv("AI_ACTOR_NAME", "Assistant IA")

CATEGORIES = {"HARDWARE", "SOFTWARE", "NETWORK", "ACCESS", "EMAIL", "OTHER"}
PRIORITIES = {"LOW", "MEDIUM", "HIGH", "URGENT"}


def _as_text(value, default: str = "") -> str:
    """Accepte les arguments natifs, textuels ou imbriqués du petit modèle."""
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip() or default
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        for key in ("value", "text", "content", "title", "description", "enum", "default", "const"):
            if key in value:
                text = _as_text(value[key], "")
                if text:
                    return text
        return " ".join(
            part for part in (_as_text(v, "") for v in value.values()) if part
        ).strip() or default
    if isinstance(value, (list, tuple)):
        return " ".join(part for part in (_as_text(v, "") for v in value) if part).strip() or default
    return str(value).strip() or default


def _choice(value, allowed: set[str], default: str) -> str:
    text = _as_text(value, "").upper()
    for token in re.findall(r"[A-Z_]+", text):
        if token in allowed:
            return token
    return default


def create_ticket(
    title: str,
    description: str,
    priority: str = "MEDIUM",
    category: str = "SOFTWARE",
) -> str:
    """Crée un ticket de support via ticket-service."""
    title = _as_text(title)
    description = _as_text(description)
    if not title or not description:
        return "❌ ÉCHEC : titre ou description manquant pour create_ticket."
    priority = _choice(priority, PRIORITIES, "MEDIUM")
    category = _choice(category, CATEGORIES, "SOFTWARE")

    headers = {
        "Content-Type": "application/json",
        "X-User-Id": AI_ACTOR_ID,
        "X-User-Email": AI_ACTOR_EMAIL,
        "X-User-Name": AI_ACTOR_NAME,
        "X-User-Role": "AGENT",
    }
    payload = {
        "title": title,
        "description": description,
        "category": category,
        "priority": priority,
    }

    try:
        # Le ticket-service appelle lui-même l'IA pour la suggestion : prévoir large.
        response = httpx.post(
            f"{TICKET_SERVICE_URL}/api/tickets",
            json=payload,
            headers=headers,
            timeout=120.0,
        )
        if response.status_code in (200, 201):
            reference = response.json().get("reference", "inconnue")
            return f"✅ SUCCÈS : ticket {reference} créé (priorité {priority})."
        return (
            f"❌ ÉCHEC : ticket-service a répondu {response.status_code} — "
            f"{response.text[:300]}"
        )
    except httpx.HTTPError as exc:
        return f"❌ ERREUR : ticket-service injoignable ({TICKET_SERVICE_URL}) — {exc}"


AVAILABLE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Crée un ticket de support informatique pour l'utilisateur.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Titre court du problème"},
                    "description": {
                        "type": "string",
                        "description": "Description détaillée du problème",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["LOW", "MEDIUM", "HIGH", "URGENT"],
                    },
                    "category": {
                        "type": "string",
                        "enum": sorted(CATEGORIES),
                    },
                },
                "required": ["title", "description"],
            },
        },
    }
]

TOOL_FUNCTIONS = {"create_ticket": create_ticket}
