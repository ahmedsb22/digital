"""Résolution automatique de l'hôte Ollama (IP Windows depuis WSL/Docker).

`host.docker.internal` ne pointe pas toujours vers l'hôte qui écoute Ollama
(le relais WSL peut répondre sur une autre interface). On construit une liste
de candidats ordonnée et on retient le premier qui répond, ce qui évite de
figer une IP dans `.env` (qui change au redémarrage).
"""
from __future__ import annotations

import logging
import os
import subprocess

log = logging.getLogger(__name__)


def _default_gateway_ip() -> str | None:
    """IP de la passerelle par défaut (hôte) sous Linux/WSL."""
    try:
        out = subprocess.run(
            ["ip", "route"], capture_output=True, text=True, timeout=3
        ).stdout
        for line in out.splitlines():
            if line.startswith("default"):
                parts = line.split()
                if "via" in parts:
                    return parts[parts.index("via") + 1]
    except Exception:
        pass
    return None


def ollama_candidates() -> list[str]:
    """URLs Ollama à essayer, de la plus spécifique à la plus générique."""
    configured = (os.getenv("OLLAMA_URL") or "").strip()
    candidates: list[str] = []

    def add(url: str | None) -> None:
        if url and url not in candidates:
            candidates.append(url.rstrip("/"))

    add(configured)
    # IP résolue automatiquement (hôte Windows depuis un conteneur WSL).
    add(f"http://{_default_gateway_ip()}:11434" if _default_gateway_ip() else None)
    add("http://host.docker.internal:11434")
    add("http://localhost:11434")
    add("http://127.0.0.1:11434")
    return candidates


def resolve_ollama_url() -> str:
    """Retourne la première URL Ollama joignable (ou la configurée par défaut)."""
    import httpx

    for url in ollama_candidates():
        try:
            with httpx.Client(timeout=2.0, trust_env=False) as client:
                if client.get(f"{url}/api/tags").status_code == 200:
                    return url
        except Exception:
            continue
    return (os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")