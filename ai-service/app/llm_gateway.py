"""Passerelle LLM multi-fournisseurs avec disjoncteur et repli.

Principes :
- le registre `llm_providers.yml` décrit les fournisseurs, leur priorité et leurs
  capacités (`supports_tools`, `supports_json`, `supports_stream`) ;
- chaque fournisseur a son propre disjoncteur : après `failure_threshold` échecs
  retentables, il est court-circuité pendant `open_seconds` ;
- `429`, `402`, timeouts et `5xx` sont retentables (bascule immédiate) ; `400`,
  `401`, `403`, `404` ne le sont pas (erreur de configuration à corriger) ;
- si tous les fournisseurs échouent, `LLMUnavailable` est levée : le RAG peut alors
  renvoyer l'extrait documentaire au lieu d'une erreur 500.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import httpx
import yaml

log = logging.getLogger(__name__)

DEFAULT_CONFIG = Path(__file__).with_name("llm_providers.yml")
RETRYABLE_STATUS = {402, 408, 409, 425, 429}



def _metrics():
    """Charge le module de métriques Prometheus (facultatif)."""
    try:
        from . import metrics

        return metrics
    except Exception:  # prometheus_client absent : métriques désactivées
        return None


def _set_breaker_metric(provider: str, state: str) -> None:
    m = _metrics()
    if m is None:
        return
    try:
        m.LLM_BREAKER.labels(provider).set(1 if state == "open" else 0)
    except Exception:
        pass


def record_call(*, route, provider, model, status, latency_ms,
                fallback_from=None, usage=None, request_id=None):
    """Journalise un appel LLM (tokens + coût estimé) et alimente les métriques.

    Ne stocke JAMAIS le prompt. Le coût `cost_usd` est estimé à partir des tokens
    (voir app/pricing.py) : c'est la source FinOps consommée par `v_roi_daily`
    et `mart_roi_daily`.
    """
    usage = usage or {}
    from .pricing import estimate_cost_usd

    cost_usd = estimate_cost_usd(provider, model, usage)
    prompt_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
    output_tokens = usage.get("completion_tokens") or usage.get("output_tokens")

    m = _metrics()
    if m is not None:
        try:
            m.LLM_REQUESTS.labels(provider, model, route, status).inc()
            m.LLM_LATENCY.labels(provider, model).observe(max(latency_ms, 0) / 1000.0)
            if prompt_tokens:
                m.LLM_TOKENS.labels(provider, "prompt").inc(int(prompt_tokens))
            if output_tokens:
                m.LLM_TOKENS.labels(provider, "completion").inc(int(output_tokens))
            if cost_usd:
                m.LLM_COST.labels(provider, model).inc(cost_usd)
            if fallback_from:
                m.LLM_FALLBACK.labels(fallback_from, provider).inc()
        except Exception as exc:
            log.debug("métriques LLM non émises : %s", exc)

    if os.getenv("LLM_CALL_LOGGING", "1") == "0":
        return
    try:
        import uuid
        from .db import connection
        with connection() as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO llm_calls
                   (request_id, route, provider, model, status, fallback_from,
                    latency_ms, prompt_tokens, output_tokens, cost_usd)
                   VALUES (%s::uuid,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (str(request_id or uuid.uuid4()), route, provider, model, status,
                 fallback_from, int(latency_ms), prompt_tokens, output_tokens, cost_usd))
    except Exception as exc:  # la journalisation ne casse jamais une réponse
        log.debug("llm_calls non écrit : %s", exc)

class LLMUnavailable(RuntimeError):
    """Aucun fournisseur n'a pu produire de réponse."""


class ProviderError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


def load_json_object(text: str) -> dict[str, Any]:
    """Extrait un objet JSON, en tolérant un bloc Markdown autour."""
    content = (text or "").strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE)
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"réponse non JSON : {content[:120]}")
    data = json.loads(content[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("objet JSON attendu")
    return data


@dataclass
class Completion:
    text: str
    provider: str
    model: str
    latency_ms: int
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)

    @property
    def used_tool(self) -> bool:
        return bool(self.tool_calls)


class CircuitBreaker:
    """Disjoncteur en mémoire, sûr entre threads (un seul worker uvicorn)."""

    def __init__(self, threshold: int = 3, open_seconds: float = 30.0,
                 half_open_probes: int = 1):
        self.threshold = max(1, int(threshold))
        self.open_seconds = max(0.0, float(open_seconds))
        self.half_open_probes = max(1, int(half_open_probes))
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            if self._opened_at is None:
                return True
            if time.monotonic() - self._opened_at >= self.open_seconds:
                # Half-open : on autorise une nouvelle tentative.
                self._opened_at = None
                self._failures = 0
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.threshold:
                self._opened_at = time.monotonic()

    @property
    def state(self) -> str:
        with self._lock:
            return "open" if self._opened_at is not None else "closed"

    @property
    def failures(self) -> int:
        with self._lock:
            return self._failures


def _raise_for_status(status: int, body: str) -> None:
    if status < 400:
        return
    retryable = status in RETRYABLE_STATUS or status >= 500
    detail = (body or "").strip()[:300]
    raise ProviderError(f"HTTP {status} : {detail}", retryable=retryable)


def _normalise_tool_calls(calls: Any) -> list[dict[str, Any]]:
    normalised: list[dict[str, Any]] = []
    for call in calls or []:
        function = (call or {}).get("function") or {}
        arguments = function.get("arguments", {})
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except (TypeError, ValueError):
                arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        normalised.append({
            "id": (call or {}).get("id"),
            "type": "function",
            "function": {"name": function.get("name"), "arguments": arguments},
        })
    return normalised


class Provider:
    def __init__(self, name: str, base_url: str, model: str, timeout: float, *,
                 supports_tools: bool = False, supports_json: bool = False,
                 supports_stream: bool = True, priority: int = 100):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = float(timeout)
        self.supports_tools = supports_tools
        self.supports_json = supports_json
        self.supports_stream = supports_stream
        self.priority = priority

    def available(self) -> bool:
        return True

    def chat(self, messages: list[dict[str, Any]], *, temperature: float,
             max_tokens: int, json_mode: bool = False,
             tools: list[dict[str, Any]] | None = None,
             timeout: float | None = None) -> dict[str, Any]:
        raise NotImplementedError

    def stream(self, messages: list[dict[str, Any]], *, temperature: float,
               max_tokens: int, timeout: float | None = None) -> Iterator[str]:
        raise NotImplementedError

    def _client(self, timeout: float | None) -> httpx.Client:
        return httpx.Client(timeout=timeout or self.timeout, trust_env=False)


class OpenAIProvider(Provider):
    """Endpoint `/chat/completions` compatible OpenAI (DeepInfra, Groq, …)."""

    def __init__(self, *, api_key: str, **kwargs: Any):
        super().__init__(**kwargs)
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def available(self) -> bool:
        if not self.api_key:
            return False
        try:
            with self._client(4.0) as client:
                response = client.get(f"{self.base_url}/models", headers=self._headers())
                return response.status_code < 400
        except Exception:
            return False

    def _payload(self, messages: list[dict[str, Any]], temperature: float,
                 max_tokens: int, json_mode: bool,
                 tools: list[dict[str, Any]] | None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode and self.supports_json:
            payload["response_format"] = {"type": "json_object"}
        if tools and self.supports_tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        return payload

    def chat(self, messages: list[dict[str, Any]], *, temperature: float,
             max_tokens: int, json_mode: bool = False,
             tools: list[dict[str, Any]] | None = None,
             timeout: float | None = None) -> dict[str, Any]:
        payload = self._payload(messages, temperature, max_tokens, json_mode, tools)
        try:
            with self._client(timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(), json=payload,
                )
        except httpx.TimeoutException as exc:
            raise ProviderError(f"timeout après {timeout or self.timeout}s") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"réseau : {exc}") from exc

        _raise_for_status(response.status_code, response.text)
        body = response.json()
        message = ((body.get("choices") or [{}])[0].get("message") or {})
        return {
            "content": (message.get("content") or "").strip(),
            "tool_calls": _normalise_tool_calls(message.get("tool_calls")),
            "usage": body.get("usage") or {},
        }

    def stream(self, messages: list[dict[str, Any]], *, temperature: float,
               max_tokens: int, timeout: float | None = None) -> Iterator[str]:
        payload = self._payload(messages, temperature, max_tokens, False, None)
        payload["stream"] = True
        try:
            with self._client(timeout) as client:
                with client.stream(
                    "POST", f"{self.base_url}/chat/completions",
                    headers=self._headers(), json=payload,
                ) as response:
                    if response.status_code >= 400:
                        body = response.read().decode("utf-8", errors="ignore")
                        _raise_for_status(response.status_code, body)
                    for line in response.iter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        piece = json.loads(data)
                        choices = piece.get("choices") or [{}]
                        content = ((choices[0].get("delta") or {}).get("content")) or ""
                        if content:
                            yield content
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(f"timeout après {timeout or self.timeout}s") from exc
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise ProviderError(f"flux interrompu : {exc}") from exc


class OllamaProvider(Provider):
    """API locale Ollama (`/api/chat`)."""

    def available(self) -> bool:
        try:
            with self._client(3.0) as client:
                return client.get(f"{self.base_url}/api/tags").status_code == 200
        except Exception:
            return False

    def _payload(self, messages: list[dict[str, Any]], temperature: float,
                 max_tokens: int, json_mode: bool,
                 tools: list[dict[str, Any]] | None, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_mode and self.supports_json:
            payload["format"] = "json"
        if tools and self.supports_tools:
            payload["tools"] = tools
        return payload

    def chat(self, messages: list[dict[str, Any]], *, temperature: float,
             max_tokens: int, json_mode: bool = False,
             tools: list[dict[str, Any]] | None = None,
             timeout: float | None = None) -> dict[str, Any]:
        payload = self._payload(messages, temperature, max_tokens, json_mode, tools, False)
        try:
            with self._client(timeout) as client:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError(f"timeout après {timeout or self.timeout}s") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"réseau : {exc}") from exc

        _raise_for_status(response.status_code, response.text)
        body = response.json()
        message = body.get("message") or {}
        return {
            "content": (message.get("content") or "").strip(),
            "tool_calls": _normalise_tool_calls(message.get("tool_calls")),
            "usage": {
                "prompt_tokens": body.get("prompt_eval_count"),
                "completion_tokens": body.get("eval_count"),
            },
        }

    def stream(self, messages: list[dict[str, Any]], *, temperature: float,
               max_tokens: int, timeout: float | None = None) -> Iterator[str]:
        payload = self._payload(messages, temperature, max_tokens, False, None, True)
        try:
            with self._client(timeout) as client:
                with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                    if response.status_code >= 400:
                        body = response.read().decode("utf-8", errors="ignore")
                        _raise_for_status(response.status_code, body)
                    for line in response.iter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        piece = json.loads(line)
                        content = (piece.get("message") or {}).get("content") or ""
                        if content:
                            yield content
                        if piece.get("done"):
                            break
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(f"timeout après {timeout or self.timeout}s") from exc
        except (httpx.HTTPError, json.JSONDecodeError) as exc:
            raise ProviderError(f"flux interrompu : {exc}") from exc


class LLMGateway:
    def __init__(self, providers: list[Provider], routing: dict[str, list[str]],
                 breaker: dict[str, Any] | None = None):
        self.providers = sorted(providers, key=lambda item: item.priority)
        self.by_name = {provider.name: provider for provider in self.providers}
        self.routing = routing or {}
        breaker = breaker or {}
        self.breakers = {
            provider.name: CircuitBreaker(
                threshold=breaker.get("failure_threshold", 3),
                open_seconds=breaker.get("open_seconds", 30),
                half_open_probes=breaker.get("half_open_probes", 1),
            )
            for provider in self.providers
        }

    @property
    def primary_name(self) -> str:
        return self.providers[0].name if self.providers else "none"

    @property
    def primary_model(self) -> str:
        return self.providers[0].model if self.providers else "none"

    def available(self) -> bool:
        return any(provider.available() for provider in self.providers)

    def _candidates(self, role: str, tools: bool, json_mode: bool) -> list[Provider]:
        names = self.routing.get(role) or self.routing.get("default")
        if not names:
            names = [provider.name for provider in self.providers]
        selected: list[Provider] = []
        for name in names:
            provider = self.by_name.get(name)
            if provider is None:
                continue
            if tools and not provider.supports_tools:
                continue
            if json_mode and not provider.supports_json:
                continue
            selected.append(provider)
        return selected

    def complete(self, role: str, messages: list[dict[str, Any]], *, temperature: float = 0.2,
                 max_tokens: int = 450, json_mode: bool = False,
                 tools: list[dict[str, Any]] | None = None) -> Completion:
        candidates = self._candidates(role, bool(tools), json_mode)
        if not candidates:
            raise LLMUnavailable(f"aucun fournisseur compatible pour le rôle « {role} »")
        failures: list[str] = []
        for provider in candidates:
            breaker = self.breakers[provider.name]
            if not breaker.allow():
                failures.append(f"{provider.name}: circuit ouvert")
                continue
            started = time.perf_counter()
            try:
                message = provider.chat(
                    messages, temperature=temperature, max_tokens=max_tokens,
                    json_mode=json_mode, tools=tools,
                )
            except ProviderError as exc:
                breaker.record_failure()
                _set_breaker_metric(provider.name, breaker.state)
                record_call(route=role, provider=provider.name, model=provider.model,
                            status="error", latency_ms=(time.perf_counter()-started)*1000)
                failures.append(f"{provider.name}: {exc}")
                if not exc.retryable:
                    raise LLMUnavailable(str(exc)) from exc
                continue
            breaker.record_success()
            _set_breaker_metric(provider.name, breaker.state)
            record_call(route=role, provider=provider.name, model=provider.model,
                        status="ok", latency_ms=(time.perf_counter()-started)*1000,
                        fallback_from=failures[0].split(":")[0] if failures else None,
                        usage=message.get("usage"))
            return Completion(
                text=message.get("content", ""),
                provider=provider.name,
                model=provider.model,
                latency_ms=int((time.perf_counter() - started) * 1000),
                tool_calls=message.get("tool_calls") or [],
                usage=message.get("usage") or {},
            )
        raise LLMUnavailable("aucun fournisseur disponible (" + "; ".join(failures) + ")")

    def stream(self, role: str, messages: list[dict[str, Any]], *, temperature: float = 0.2,
               max_tokens: int = 450) -> tuple[Iterator[str], dict[str, Any]]:
        meta: dict[str, Any] = {"provider": None, "model": None}
        return self._stream(role, messages, meta, temperature, max_tokens), meta

    def _stream(self, role: str, messages: list[dict[str, Any]], meta: dict[str, Any],
                temperature: float, max_tokens: int) -> Iterator[str]:
        candidates = [provider for provider in self._candidates(role, False, False)
                      if provider.supports_stream]
        if not candidates:
            raise LLMUnavailable(f"aucun fournisseur streaming pour le rôle « {role} »")
        failures: list[str] = []
        for provider in candidates:
            breaker = self.breakers[provider.name]
            if not breaker.allow():
                failures.append(f"{provider.name}: circuit ouvert")
                continue
            iterator = provider.stream(messages, temperature=temperature, max_tokens=max_tokens)
            try:
                first = next(iterator)
            except StopIteration:
                breaker.record_failure()
                failures.append(f"{provider.name}: flux vide")
                continue
            except ProviderError as exc:
                breaker.record_failure()
                failures.append(f"{provider.name}: {exc}")
                if not exc.retryable:
                    raise LLMUnavailable(str(exc)) from exc
                continue
            breaker.record_success()
            meta.update(provider=provider.name, model=provider.model)
            yield first
            try:
                yield from iterator
            except ProviderError as exc:
                raise LLMUnavailable(f"flux interrompu ({provider.name}) : {exc}") from exc
            return
        raise LLMUnavailable("aucun fournisseur streaming disponible (" + "; ".join(failures) + ")")

    def breaker_states(self) -> dict[str, str]:
        return {name: breaker.state for name, breaker in self.breakers.items()}


def _build_provider(entry: dict[str, Any], use_env: bool) -> Provider | None:
    if entry.get("enabled", True) is False:
        return None
    name = str(entry.get("name") or "").strip()
    provider_type = str(entry.get("type") or "openai").strip().lower()
    base_url = str(entry.get("base_url") or "").rstrip("/")
    model = str(entry.get("model") or "").strip()
    timeout = float(entry.get("timeout_s", 60))
    priority = int(entry.get("priority", 100))

    if use_env and provider_type == "openai":
        # Les variables LLM_API_* restent réservées au fournisseur historique
        # (deepinfra) pour ne pas écraser Groq ou un autre endpoint OpenAI.
        legacy = bool(entry.get("legacy_env", name == "deepinfra"))
        if legacy:
            base_url = os.getenv("LLM_API_BASE", base_url).rstrip("/")
            model = os.getenv("LLM_API_MODEL", model).strip()
            timeout = float(os.getenv("LLM_API_TIMEOUT_SECONDS", timeout))
        if entry.get("base_url_env"):
            base_url = os.getenv(entry["base_url_env"], base_url).rstrip("/")
        if entry.get("model_env"):
            model = os.getenv(entry["model_env"], model).strip()
        if entry.get("timeout_env"):
            timeout = float(os.getenv(entry["timeout_env"], timeout))
    if use_env and provider_type == "ollama":
        from .net import resolve_ollama_url

        base_url = resolve_ollama_url()
        model = os.getenv("LLM_MODEL", model).strip()
        timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", timeout))

    common = dict(
        name=name, base_url=base_url, model=model, timeout=timeout,
        supports_tools=bool(entry.get("supports_tools", False)),
        supports_json=bool(entry.get("supports_json", False)),
        supports_stream=bool(entry.get("supports_stream", True)),
        priority=priority,
    )
    if provider_type == "openai":
        key_env = str(entry.get("api_key_env") or "LLM_API_KEY")
        api_key = os.getenv(key_env, "").strip()
        if not api_key and entry.get("required_key", True):
            log.warning("Fournisseur %s ignoré : %s absent", name, key_env)
            return None
        return OpenAIProvider(api_key=api_key, **common)
    if provider_type == "ollama":
        return OllamaProvider(**common)
    log.warning("Fournisseur %s ignoré : type inconnu %s", name, provider_type)
    return None


def build_gateway(config_path: str | Path | None = None,
                  use_env: bool = True) -> LLMGateway:
    path = Path(config_path or os.getenv("LLM_PROVIDERS_FILE") or DEFAULT_CONFIG)
    data: dict[str, Any] = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    else:
        log.warning("Registre %s absent : aucun fournisseur configuré", path)
    providers = [
        provider for provider in (
            _build_provider(entry, use_env) for entry in data.get("providers", [])
        ) if provider is not None
    ]
    return LLMGateway(
        providers,
        routing=data.get("routing") or {},
        breaker=data.get("breaker") or {},
    )
