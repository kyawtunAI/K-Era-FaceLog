"""Environment settings. Secrets stay in the environment, never in code."""

from __future__ import annotations

import os
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "openai/gpt-oss-120b"
DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"


def models_dir() -> Path:
    override = os.environ.get("FACE_MODELS_DIR", "").strip()
    if override:
        return Path(override)
    return API_ROOT / "models"


def prompts_dir() -> Path:
    return API_ROOT / "prompts"


def llm_base_url() -> str:
    return os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")


def llm_model() -> str:
    return os.environ.get("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def llm_api_key() -> str | None:
    """Groq free key. LLM_API_KEY is the name in the design. GROQ_API_KEY is an alias."""
    for name in ("LLM_API_KEY", "GROQ_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def database_url() -> str | None:
    value = os.environ.get("DATABASE_URL", "").strip()
    return value or None


def web_origins() -> list[str]:
    raw = os.environ.get("WEB_ORIGIN", "http://localhost:3000")
    return [part.strip() for part in raw.split(",") if part.strip()]
