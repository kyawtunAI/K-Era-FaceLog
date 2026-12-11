#!/usr/bin/env python3
"""Check the API Groq tool-call spike. Python standard library only.

The API must already be running. It reads LLM_API_KEY or GROQ_API_KEY.
This script does not take the key.

Local:
    python3 scripts/check_groq.py

Deployed API (private; Vercel Authentication). A 401 means set
VERCEL_AUTOMATION_BYPASS_SECRET, sent as x-vercel-protection-bypass:
    API_URL=https://kera-facelog-ai-api-k-era1.vercel.app python3 scripts/check_groq.py

Prints PASS or FAIL, the API status, the Groq status, latency, and the model.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any


def judge(api_status: int, body: dict[str, Any]) -> bool:
    return (
        api_status == 200 and body.get("ok") is True and body.get("tool_called") == "late_ranking"
    )


def format_report(
    api_status: int | None,
    api_latency_ms: float | None,
    body: dict[str, Any] | None,
    reason: str | None,
) -> str:
    passed = body is not None and api_status is not None and judge(api_status, body)
    lines = [f"RESULT: {'PASS' if passed else 'FAIL'}"]
    lines.append(f"api_http_status: {api_status if api_status is not None else 'none'}")
    if api_latency_ms is not None:
        lines.append(f"api_latency_ms: {api_latency_ms:.1f}")
    if body is None:
        lines.append("groq_http_status: none")
        lines.append("latency_ms: none")
        lines.append("model: none")
        if reason:
            lines.append(f"reason: {reason}")
        return "\n".join(lines)

    latency = body.get("latency_ms")
    groq_status = body.get("groq_http_status")
    lines.append(f"groq_http_status: {groq_status if groq_status is not None else 'none'}")
    lines.append(f"latency_ms: {latency if latency is not None else 'none'}")
    lines.append(f"model: {body.get('model') or 'none'}")
    lines.append(f"tool_called: {body.get('tool_called') or 'none'}")
    lines.append(
        f"tokens_in: {body.get('tokens_in') if body.get('tokens_in') is not None else 'none'}"
    )
    lines.append(
        f"tokens_out: {body.get('tokens_out') if body.get('tokens_out') is not None else 'none'}"
    )
    cost = body.get("cost_usd")
    lines.append(f"cost_usd: {cost if cost is not None else 'none'}")
    if body.get("cost_basis"):
        lines.append(f"cost_basis: {body['cost_basis']}")
    if body.get("answer"):
        lines.append(f"answer: {body['answer']}")
    if body.get("tool_arguments") is not None:
        lines.append("tool_arguments: " + json.dumps(body["tool_arguments"], ensure_ascii=False))
    if body.get("error"):
        lines.append(f"error: {body['error']}")
    if reason:
        lines.append(f"reason: {reason}")
    return "\n".join(lines)


def protection_headers() -> dict[str, str]:
    """Bypass header for a deployment behind Vercel Authentication. Empty if unset."""
    secret = os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET", "").strip()
    if not secret:
        return {}
    return {"x-vercel-protection-bypass": secret}


def main() -> int:
    base = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
    url = base + "/api/v1/spike/groq"
    headers = protection_headers()
    request = urllib.request.Request(url, data=b"", method="POST", headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            api_status = response.status
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        api_status = exc.code
        raw = exc.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(format_report(None, None, None, str(exc.reason)))
        return 1
    api_latency_ms = (time.perf_counter() - started) * 1000
    auth_reason = None
    if api_status == 401 and "x-vercel-protection-bypass" not in headers:
        auth_reason = "401 from Vercel Authentication; set VERCEL_AUTOMATION_BYPASS_SECRET"
    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        reason = auth_reason or "response was not JSON"
        print(format_report(api_status, api_latency_ms, None, reason))
        return 1
    if not isinstance(body, dict):
        print(format_report(api_status, api_latency_ms, None, "response was not a JSON object"))
        return 1
    print(format_report(api_status, api_latency_ms, body, auth_reason))
    return 0 if judge(api_status, body) else 1


if __name__ == "__main__":
    sys.exit(main())
