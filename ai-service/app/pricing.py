"""Calcul du coût FinOps des appels LLM (USD) à partir des tokens.

Le coût n'est jamais stocké par le fournisseur : il est **estimé** à partir des
tokens renvoyés dans ``usage`` et d'une table de prix (USD pour 1 M de tokens).
Les prix sont surchargeables par variable d'environnement
``LLM_PRICE_<PROVIDER>_<MODEL>`` (normalisé) ou via ``LLM_PRICING_FILE`` (YAML),
pour rester exacts sans toucher au code. Ollama (local) a un coût nul.
"""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path

log = logging.getLogger(__name__)

# USD par 1 000 000 de tokens (input, output). Ordre de grandeur public
# novembre 2026 ; à ajuster via LLM_PRICING_FILE si besoin.
DEFAULT_PRICES: dict[str, dict[str, float]] = {
    "groq": {
        "openai/gpt-oss-120b": {"input": 0.15, "output": 0.60},
        "openai/gpt-oss-20b": {"input": 0.10, "output": 0.30},
        "llama-3.1-8b-instant": {"input": 0.05, "output": 0.08},
        "llama-3.3-70b-versatile": {"input": 0.59, "output": 0.79},
    },
    "deepinfra": {
        "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo": {"input": 0.12, "output": 0.12},
    },
    "openrouter": {
        "meta-llama/llama-3.1-8b-instruct:free": {"input": 0.0, "output": 0.0},
    },
    "mistral": {"mistral-small-latest": {"input": 0.20, "output": 0.60}},
    "gemini": {"gemini-2.0-flash": {"input": 0.10, "output": 0.40}},
    # Ollama : local, coût nul (l'électricité n'est pas facturée par token).
    "ollama": {},
}

_FALLBACK = {"input": 0.0, "output": 0.0}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").lower()).strip("_")


def _load_file_prices() -> dict[str, dict[str, float]]:
    path = os.getenv("LLM_PRICING_FILE")
    if not path:
        return {}
    file = Path(path)
    if not file.exists():
        return {}
    try:
        import yaml  # PyYAML déjà requis par le service

        data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
        return data if isinstance(data, dict) else {}
    except Exception as exc:  # pragma: no cover - configuration facultative
        log.warning("LLM_PRICING_FILE illisible (%s)", exc)
        return {}


def price_for(provider: str, model: str) -> dict[str, float]:
    """Retourne ``{"input": float, "output": float}`` (USD / 1M tokens)."""
    provider_key = (provider or "").strip().lower()
    # 1) fichier YAML éventuel (prioritaire)
    file_prices = _load_file_prices()
    if provider_key in file_prices and isinstance(file_prices[provider_key], dict):
        entry = file_prices[provider_key]
        if model in entry:
            return _coerce(entry[model])
        if "default" in entry:
            return _coerce(entry["default"])
    # 2) variable d'environnement dédiée
    env_key = f"LLM_PRICE_{_norm(provider)}_{_norm(model)}".upper()
    if os.getenv(env_key):
        try:
            value = float(os.getenv(env_key, "0"))
            return {"input": value, "output": value}
        except ValueError:
            pass
    # 3) table par défaut
    table = DEFAULT_PRICES.get(provider_key, {})
    if model in table:
        return dict(table[model])
    if "default" in table:
        return dict(table["default"])
    return dict(_FALLBACK)


def _coerce(entry: dict) -> dict[str, float]:
    try:
        return {"input": float(entry.get("input", 0.0)), "output": float(entry.get("output", 0.0))}
    except (TypeError, ValueError):
        return dict(_FALLBACK)


def estimate_cost_usd(provider: str, model: str, usage: dict | None) -> float:
    """Coût estimé en USD à partir de ``usage`` (prompt/completion tokens)."""
    usage = usage or {}
    prompt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    output = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    if prompt <= 0 and output <= 0:
        return 0.0
    price = price_for(provider, model)
    cost = (prompt / 1_000_000.0) * price["input"] + (output / 1_000_000.0) * price["output"]
    return round(cost, 6)