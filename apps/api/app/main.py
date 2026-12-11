"""FastAPI app. Vercel loads the `app` object from this file."""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import database_url, llm_api_key, web_origins
from app.face.pipeline import models_present, process_frames
from app.llm.groq_spike import run_groq_spike

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("facelog").setLevel(logging.INFO)

app = FastAPI(title="K-Era FaceLog AI API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=web_origins(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

MAX_FRAME_BYTES = 2_000_000


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.get("/api/v1/health")
def health() -> dict[str, object]:
    return {"ok": True, "db": ping_db(), "models_present": models_present()}


@app.post("/api/v1/spike/face")
async def spike_face(frames: list[UploadFile] = File(...)) -> JSONResponse:
    if len(frames) != 3:
        return error(400, "bad_frames", "Send exactly 3 JPEG frames in the frames field.")
    blobs: list[bytes] = []
    for frame in frames:
        blob = await frame.read()
        if len(blob) > MAX_FRAME_BYTES:
            return error(400, "frame_too_large", "Each frame must be 2 MB or smaller.")
        blobs.append(blob)
    if not models_present():
        return error(
            503,
            "models_missing",
            "Face models are not on disk. Run python scripts/download_models.py.",
        )
    try:
        report = process_frames(blobs)
    except FileNotFoundError as exc:
        return error(503, "models_missing", str(exc))
    return JSONResponse(status_code=200, content=report)


@app.post("/api/v1/spike/groq")
def spike_groq() -> JSONResponse:
    """Call openai/gpt-oss-120b with one tool and the Burmese prompt on disk."""
    if llm_api_key() is None:
        result = run_groq_spike()
        body = result.as_dict()
        body["error_detail"] = {
            "code": "llm_key_missing",
            "message": "Set LLM_API_KEY or GROQ_API_KEY on the API.",
        }
        return JSONResponse(status_code=503, content=body)
    started = time.perf_counter()
    result = run_groq_spike()
    body = result.as_dict()
    body["handler_ms"] = round((time.perf_counter() - started) * 1000, 1)
    groq_status = body.get("groq_http_status")
    status = 200 if groq_status == 200 else 502
    return JSONResponse(status_code=status, content=body)


def ping_db() -> str:
    url = database_url()
    if not url:
        return "not_configured"
    try:
        import psycopg
    except ImportError:
        return "driver_missing"
    try:
        with psycopg.connect(url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("select '[1,2]'::vector")
                row = cur.fetchone()
        if row is None:
            return "error"
        return "ok"
    except Exception as exc:
        logging.getLogger("facelog.db").warning("db ping failed: %s", type(exc).__name__)
        return "error"
