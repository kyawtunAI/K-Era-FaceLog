"""One Groq tool call with a Burmese question. T0.6 spike, not the assistant."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx

from app.config import llm_api_key, llm_base_url, llm_model, prompts_dir

logger = logging.getLogger("facelog.llm")

TOOL_NAME = "late_ranking"
# Free plan. This spike does not call a billing API.
COST_USD = 0.0
COST_BASIS = "groq_free_plan"


@dataclass
class GroqSpikeResult:
    ok: bool
    groq_http_status: int | None
    latency_ms: float
    model: str
    tool_called: str | None
    tool_arguments: dict[str, Any] | str | None
    answer: str | None
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: float
    cost_basis: str
    error: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "groq_http_status": self.groq_http_status,
            "latency_ms": round(self.latency_ms, 1),
            "model": self.model,
            "tool_called": self.tool_called,
            "tool_arguments": self.tool_arguments,
            "answer": self.answer,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cost_usd": self.cost_usd,
            "cost_basis": self.cost_basis,
            "error": self.error,
        }


def load_user_prompt() -> str:
    return (prompts_dir() / "groq_spike_user.txt").read_text(encoding="utf-8").strip()


def build_payload(today: date | None = None) -> dict[str, Any]:
    day = (today or date.today()).isoformat()
    system = (prompts_dir() / "groq_spike_system.txt").read_text(encoding="utf-8").strip()
    system = system.replace("{today}", day)
    user = load_user_prompt()
    tool = json.loads((prompts_dir() / "groq_spike_tool.json").read_text(encoding="utf-8"))
    return {
        "model": llm_model(),
        "temperature": 0,
        "max_tokens": 600,
        "reasoning_effort": "low",
        "tool_choice": {"type": "function", "function": {"name": TOOL_NAME}},
        "tools": [tool],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }


def run_groq_spike(
    client: httpx.Client | None = None, api_key: str | None = None
) -> GroqSpikeResult:
    """Call Groq chat completions with one tool. Logs tokens and a $0 free-plan cost."""
    model = llm_model()
    key = api_key if api_key is not None else llm_api_key()
    if not key:
        logger.info(
            "llm_call provider=groq model=%s tokens_in=none tokens_out=none cost_usd=0.00 "
            "basis=%s latency_ms=0 error=llm_key_missing",
            model,
            COST_BASIS,
        )
        return GroqSpikeResult(
            ok=False,
            groq_http_status=None,
            latency_ms=0,
            model=model,
            tool_called=None,
            tool_arguments=None,
            answer=None,
            tokens_in=None,
            tokens_out=None,
            cost_usd=COST_USD,
            cost_basis=COST_BASIS,
            error="llm_key_missing",
        )

    payload = build_payload()
    url = f"{llm_base_url()}/chat/completions"
    owns_client = client is None
    http = client or httpx.Client(timeout=60.0)
    started = time.perf_counter()
    try:
        response = http.post(
            url,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=payload,
        )
    except httpx.HTTPError as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        _log(model, None, None, latency_ms, f"transport:{type(exc).__name__}")
        return GroqSpikeResult(
            ok=False,
            groq_http_status=None,
            latency_ms=latency_ms,
            model=model,
            tool_called=None,
            tool_arguments=None,
            answer=None,
            tokens_in=None,
            tokens_out=None,
            cost_usd=COST_USD,
            cost_basis=COST_BASIS,
            error=f"transport:{type(exc).__name__}",
        )
    finally:
        if owns_client:
            http.close()

    latency_ms = (time.perf_counter() - started) * 1000
    body_text = response.text
    try:
        body = response.json()
    except json.JSONDecodeError:
        _log(model, None, None, latency_ms, "bad_json")
        return GroqSpikeResult(
            ok=False,
            groq_http_status=response.status_code,
            latency_ms=latency_ms,
            model=model,
            tool_called=None,
            tool_arguments=None,
            answer=None,
            tokens_in=None,
            tokens_out=None,
            cost_usd=COST_USD,
            cost_basis=COST_BASIS,
            error=f"bad_json:{body_text[:300]}",
        )

    usage = body.get("usage") or {}
    tokens_in = _as_int(usage.get("prompt_tokens"))
    tokens_out = _as_int(usage.get("completion_tokens"))
    parsed = _parse_message(body)
    returned_model = body.get("model") or model
    error = None
    ok = response.status_code == 200 and parsed["tool_called"] == TOOL_NAME
    if response.status_code != 200:
        error = _error_snippet(body, body_text)
        ok = False
    elif parsed["tool_called"] != TOOL_NAME:
        error = "no_tool_call"
        ok = False

    _log(returned_model, tokens_in, tokens_out, latency_ms, error)
    return GroqSpikeResult(
        ok=ok,
        groq_http_status=response.status_code,
        latency_ms=latency_ms,
        model=str(returned_model),
        tool_called=parsed["tool_called"],
        tool_arguments=parsed["tool_arguments"],
        answer=parsed["answer"],
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=COST_USD,
        cost_basis=COST_BASIS,
        error=error,
    )


def _parse_message(body: dict[str, Any]) -> dict[str, Any]:
    choices = body.get("choices") or []
    message = (choices[0] or {}).get("message") if choices else {}
    if not isinstance(message, dict):
        message = {}
    content = message.get("content")
    answer = content.strip() if isinstance(content, str) and content.strip() else None
    tool_called = None
    tool_arguments: dict[str, Any] | str | None = None
    tool_calls = message.get("tool_calls") or []
    if tool_calls and isinstance(tool_calls[0], dict):
        function = tool_calls[0].get("function") or {}
        name = function.get("name")
        tool_called = str(name) if name else None
        raw_args = function.get("arguments")
        if isinstance(raw_args, str):
            try:
                tool_arguments = json.loads(raw_args)
            except json.JSONDecodeError:
                tool_arguments = raw_args
        elif isinstance(raw_args, dict):
            tool_arguments = raw_args
    return {"answer": answer, "tool_called": tool_called, "tool_arguments": tool_arguments}


def _error_snippet(body: dict[str, Any], raw: str) -> str:
    err = body.get("error")
    if isinstance(err, dict):
        message = err.get("message") or err.get("code") or "groq_error"
        return str(message)[:300]
    return raw[:300]


def _as_int(value: Any) -> int | None:
    if isinstance(value, int):
        return value
    return None


def _log(
    model: str,
    tokens_in: int | None,
    tokens_out: int | None,
    latency_ms: float,
    error: str | None,
) -> None:
    logger.info(
        "llm_call provider=groq model=%s tokens_in=%s tokens_out=%s cost_usd=%.2f basis=%s "
        "latency_ms=%.1f error=%s",
        model,
        tokens_in if tokens_in is not None else "none",
        tokens_out if tokens_out is not None else "none",
        COST_USD,
        COST_BASIS,
        latency_ms,
        error or "none",
    )
