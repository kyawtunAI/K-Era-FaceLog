"""Groq spike tests. The live call runs only when a key is in the environment."""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.llm.groq_spike import TOOL_NAME, load_user_prompt, run_groq_spike
from app.main import app


def _tool_response(
    status: int = 200, tool: str | None = TOOL_NAME, content: str = "Ko Min Thu"
) -> dict:
    message: dict = {"content": content}
    if tool:
        message["tool_calls"] = [
            {
                "type": "function",
                "function": {
                    "name": tool,
                    "arguments": '{"date_from":"2026-11-01","date_to":"2026-11-30","limit":3}',
                },
            }
        ]
    return {
        "model": "openai/gpt-oss-120b",
        "choices": [{"message": message}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 40},
    }


def test_user_prompt_is_burmese() -> None:
    text = load_user_prompt()
    assert any("\u1000" <= char <= "\u109f" for char in text)


def test_tool_call_is_logged_as_free(caplog: pytest.LogCaptureFixture) -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content.decode())
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(200, json=_tool_response())

    with caplog.at_level("INFO", logger="facelog.llm"):
        result = run_groq_spike(
            client=httpx.Client(transport=httpx.MockTransport(handler)), api_key="test-key"
        )

    body = seen["body"]
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["temperature"] == 0
    assert body["max_tokens"] == 600
    assert body["reasoning_effort"] == "low"
    assert body["tool_choice"]["function"]["name"] == TOOL_NAME
    assert body["tools"][0]["function"]["name"] == TOOL_NAME
    assert result.ok is True
    assert result.tool_called == TOOL_NAME
    assert result.tool_arguments["limit"] == 3
    assert result.answer == "Ko Min Thu"
    assert result.tokens_in == 120
    assert result.tokens_out == 40
    assert result.cost_usd == 0.0
    assert result.groq_http_status == 200
    assert "cost_usd=0.00" in caplog.text
    assert "tokens_in=120" in caplog.text
    assert "tokens_out=40" in caplog.text


def test_missing_tool_call_fails() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_tool_response(tool=None, content="I do not know"))

    result = run_groq_spike(
        client=httpx.Client(transport=httpx.MockTransport(handler)), api_key="test-key"
    )
    assert result.ok is False
    assert result.error == "no_tool_call"
    assert result.answer == "I do not know"


def test_groq_error_status_is_kept() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    result = run_groq_spike(
        client=httpx.Client(transport=httpx.MockTransport(handler)), api_key="test-key"
    )
    assert result.ok is False
    assert result.groq_http_status == 401
    assert result.cost_usd == 0.0
    assert "invalid key" in (result.error or "")


def test_endpoint_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    response = TestClient(app).post("/api/v1/spike/groq")
    assert response.status_code == 503
    body = response.json()
    assert body["ok"] is False
    assert body["error"] == "llm_key_missing"
    assert body["cost_usd"] == 0.0


def test_endpoint_returns_spike_body(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")

    class Fake:
        def as_dict(self) -> dict:
            return {
                "ok": True,
                "groq_http_status": 200,
                "latency_ms": 12.5,
                "model": "openai/gpt-oss-120b",
                "tool_called": TOOL_NAME,
                "tool_arguments": {"limit": 3},
                "answer": "sample",
                "tokens_in": 10,
                "tokens_out": 4,
                "cost_usd": 0.0,
                "cost_basis": "groq_free_plan",
                "error": None,
            }

    monkeypatch.setattr("app.main.run_groq_spike", lambda: Fake())
    response = TestClient(app).post("/api/v1/spike/groq")
    assert response.status_code == 200
    assert response.json()["tool_called"] == TOOL_NAME
    assert response.json()["tokens_out"] == 4


@pytest.mark.skipif(
    not __import__("os").environ.get("GROQ_API_KEY")
    and not __import__("os").environ.get("LLM_API_KEY"),
    reason="GROQ_API_KEY is not set; live Groq call not run",
)
def test_live_groq_tool_call() -> None:
    result = run_groq_spike()
    assert result.groq_http_status == 200
    assert result.ok is True
    assert result.tool_called == TOOL_NAME
    assert result.model
    assert result.cost_usd == 0.0
