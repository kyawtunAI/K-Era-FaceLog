from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from check_groq import format_report, judge, protection_headers  # noqa: E402


def test_judge_pass() -> None:
    body = {"ok": True, "tool_called": "late_ranking", "model": "openai/gpt-oss-120b"}
    assert judge(200, body) is True
    text = format_report(
        200,
        10.0,
        {
            **body,
            "groq_http_status": 200,
            "latency_ms": 8,
            "tokens_in": 1,
            "tokens_out": 2,
            "cost_usd": 0,
        },
        None,
    )
    assert text.startswith("RESULT: PASS")
    assert "groq_http_status: 200" in text
    assert "latency_ms: 8" in text
    assert "model: openai/gpt-oss-120b" in text


def test_judge_fail_without_tool() -> None:
    body = {
        "ok": False,
        "tool_called": None,
        "model": "openai/gpt-oss-120b",
        "groq_http_status": 200,
        "latency_ms": 5,
        "tokens_in": 1,
        "tokens_out": 1,
        "cost_usd": 0,
    }
    assert judge(200, body) is False
    assert format_report(200, 5, body, None).startswith("RESULT: FAIL")


def test_protection_header_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VERCEL_AUTOMATION_BYPASS_SECRET", raising=False)
    assert protection_headers() == {}
    monkeypatch.setenv("VERCEL_AUTOMATION_BYPASS_SECRET", "secret-value")
    assert protection_headers() == {"x-vercel-protection-bypass": "secret-value"}


def test_google_sheet_check_missing_env() -> None:
    env = os.environ.copy()
    env.pop("GOOGLE_SA_JSON", None)
    env.pop("GOOGLE_TEST_SHEET_ID", None)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_google_sheet.py")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "RESULT: FAIL" in proc.stdout
    assert "GOOGLE_SA_JSON" in proc.stdout
