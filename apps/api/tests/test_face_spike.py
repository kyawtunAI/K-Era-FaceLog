from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.face.pipeline import expanded_box, reset_runtime_for_tests
from app.main import app

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from download_models import ensure_models  # noqa: E402


def test_expanded_box_grows_and_stays_inside() -> None:
    left, top, right, bottom = expanded_box(100, 80, (40, 30, 20, 20), 2.7)
    assert 0 <= left < right < 100
    assert 0 <= top < bottom < 80
    assert right - left > 20


def test_face_spike_rejects_wrong_count() -> None:
    response = TestClient(app).post(
        "/api/v1/spike/face",
        files=[("frames", ("a.jpg", b"not-a-jpeg", "image/jpeg"))],
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_frames"


def test_face_spike_missing_models(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("FACE_MODELS_DIR", str(tmp_path))
    reset_runtime_for_tests()
    blobs = [_jpeg(color) for color in (0, 40, 80)]
    response = TestClient(app).post(
        "/api/v1/spike/face",
        files=[
            ("frames", (f"{index}.jpg", blob, "image/jpeg")) for index, blob in enumerate(blobs)
        ],
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "models_missing"


def test_face_spike_blank_frames_return_timings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FACE_MODELS_DIR", raising=False)
    reset_runtime_for_tests()
    ensure_models()
    reset_runtime_for_tests()
    blobs = [_jpeg(color) for color in (10, 20, 30)]
    response = TestClient(app).post(
        "/api/v1/spike/face",
        files=[
            ("frames", (f"{index}.jpg", blob, "image/jpeg")) for index, blob in enumerate(blobs)
        ],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert len(body["frames"]) == 3
    assert body["total_ms"] >= 0
    for frame in body["frames"]:
        assert frame["face_count"] == 0
        assert frame["detect_ms"] is not None
        assert frame["error"] is None


def _jpeg(gray: int) -> bytes:
    image = np.full((120, 160, 3), gray, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", image)
    assert ok
    return encoded.tobytes()
