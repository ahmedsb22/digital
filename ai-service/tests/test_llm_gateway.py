"""Tests de la passerelle LLM avec un faux fournisseur HTTP local.

Aucun réseau externe, aucun crédit consommé : deux « fournisseurs » pointent vers
le même serveur de test, sur deux chemins distincts (`/primary/v1`, `/backup/v1`).
"""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.llm import LLMClient
from app.llm_gateway import LLMUnavailable, build_gateway

MESSAGES = [{"role": "user", "content": "Bonjour"}]
TOOLS = [{
    "type": "function",
    "function": {
        "name": "create_ticket",
        "description": "Crée un ticket",
        "parameters": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
}]


class FakeState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.modes = {"primary": "ok", "backup": "ok"}
        self.calls = {"primary": 0, "backup": 0}

    def set(self, provider: str, mode: str) -> None:
        with self.lock:
            self.modes[provider] = mode

    def record(self, provider: str) -> None:
        with self.lock:
            self.calls[provider] += 1

    def count(self, provider: str) -> int:
        with self.lock:
            return self.calls[provider]


def make_handler(state: FakeState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # silence
            return

        def _provider(self) -> str:
            return self.path.split("/")[1]

        def _send(self, status: int, payload: dict | None = None,
                  raw: bytes | None = None, content_type: str = "application/json") -> None:
            body = raw if raw is not None else json.dumps(payload or {}).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            provider = self._provider()
            if self.path.endswith("/models"):
                self._send(200, {"data": [{"id": provider}]})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):  # noqa: N802
            provider = self._provider()
            state.record(provider)
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            mode = state.modes.get(provider, "ok")

            if mode == "timeout":
                time.sleep(0.6)
                self._send(200, {"choices": [{"message": {"content": "trop tard"}}]})
                return
            if mode.isdigit():
                self._send(int(mode), {"error": {"message": f"mode {mode}"}})
                return
            if payload.get("stream"):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for piece in ("Bon", "jour"):
                    chunk = {"choices": [{"delta": {"content": piece}}]}
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                return
            if mode == "tool":
                self._send(200, {"choices": [{"message": {
                    "content": "",
                    "tool_calls": [{
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "create_ticket",
                            "arguments": "{\"title\": \"VPN cassé\"}",
                        },
                    }],
                }}]})
                return
            if mode == "json":
                self._send(200, {"choices": [{"message": {
                    "content": json.dumps({"query": "vpn accès distant", "keywords": ["vpn"]})
                }}]})
                return
            self._send(200, {
                "choices": [{"message": {"content": f"réponse {provider}"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            })

    return Handler


@pytest.fixture()
def fake(tmp_path, monkeypatch):
    state = FakeState()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    config = tmp_path / "llm_providers.yml"
    config.write_text(
        f"""
providers:
  - name: primary
    type: openai
    base_url: http://127.0.0.1:{port}/primary/v1
    model: fake-primary
    api_key_env: TEST_KEY
    supports_tools: true
    supports_json: true
    supports_stream: true
    timeout_s: 0.2
    priority: 10
  - name: backup
    type: openai
    base_url: http://127.0.0.1:{port}/backup/v1
    model: fake-backup
    api_key_env: TEST_KEY
    supports_tools: true
    supports_json: true
    supports_stream: true
    timeout_s: 2
    priority: 20
routing:
  default: [primary, backup]
  tools: [primary, backup]
  rewrite: [primary, backup]
  rerank: [primary, backup]
breaker:
  failure_threshold: 3
  open_seconds: 60
  half_open_probes: 1
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("TEST_KEY", "test-key")
    monkeypatch.setenv("LLM_CALL_LOGGING", "0")
    gateway = build_gateway(config, use_env=False)
    yield gateway, state
    server.shutdown()
    server.server_close()


def test_429_bascule_sur_le_second_fournisseur(fake):
    gateway, state = fake
    state.set("primary", "429")
    result = gateway.complete("default", MESSAGES)
    assert result.provider == "backup"
    assert result.text == "réponse backup"


def test_402_bascule_aussi(fake):
    gateway, state = fake
    state.set("primary", "402")
    result = gateway.complete("default", MESSAGES)
    assert result.provider == "backup"


def test_trois_timeouts_ouvrent_le_disjoncteur(fake):
    gateway, state = fake
    state.set("primary", "timeout")

    for _ in range(3):
        result = gateway.complete("default", MESSAGES)
        assert result.provider == "backup"

    assert gateway.breaker_states()["primary"] == "open"
    assert state.count("primary") == 3

    # Le fournisseur est court-circuité : plus aucun appel, même s'il est rétabli.
    state.set("primary", "ok")
    result = gateway.complete("default", MESSAGES)
    assert result.provider == "backup"
    assert state.count("primary") == 3


def test_tout_en_panne_leve_llm_unavailable(fake):
    gateway, state = fake
    state.set("primary", "500")
    state.set("backup", "500")
    with pytest.raises(LLMUnavailable):
        gateway.complete("default", MESSAGES)


def test_401_non_retentable_ne_bascule_pas(fake):
    gateway, state = fake
    state.set("primary", "401")
    with pytest.raises(LLMUnavailable):
        gateway.complete("default", MESSAGES)
    assert state.count("backup") == 0


def test_json_answer_parse_le_json(fake):
    gateway, state = fake
    state.set("primary", "json")
    client = LLMClient(gateway=gateway)
    data = client.json_answer("rewrite", "système", "question")
    assert data["query"] == "vpn accès distant"
    assert data["keywords"] == ["vpn"]


def test_tool_calling_normalise_les_arguments(fake):
    gateway, state = fake
    state.set("primary", "tool")
    client = LLMClient(gateway=gateway)
    completion = client.chat_with_tools("tools", MESSAGES, TOOLS)
    assert completion.provider == "primary"
    assert completion.tool_calls[0]["function"]["name"] == "create_ticket"
    assert completion.tool_calls[0]["function"]["arguments"] == {"title": "VPN cassé"}


def test_streaming_nominal(fake):
    gateway, _ = fake
    iterator, meta = gateway.stream("default", MESSAGES)
    assert "".join(iterator) == "Bonjour"
    assert meta == {"provider": "primary", "model": "fake-primary"}


def test_streaming_bascule_avant_le_premier_token(fake):
    gateway, state = fake
    state.set("primary", "429")
    iterator, meta = gateway.stream("default", MESSAGES)
    assert "".join(iterator) == "Bonjour"
    assert meta == {"provider": "backup", "model": "fake-backup"}


def test_health_utilise_les_endpoints_disponibles(fake):
    gateway, state = fake
    assert gateway.available() is True
    state.set("primary", "500")
    # /models reste accessible : la disponibilité ne teste pas l'inférence.
    assert gateway.primary_name == "primary"
    assert gateway.primary_model == "fake-primary"
