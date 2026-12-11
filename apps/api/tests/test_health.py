from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_health_ok_without_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["db"] == "not_configured"
    assert "models_present" in body
