from app.main import app
from fastapi.testclient import TestClient


def test_privacy_routes_are_distinct_and_protected() -> None:
    with TestClient(app) as client:
        assert client.post("/api/v1/me/exports").status_code == 401
        assert client.get("/api/v1/me/exports").status_code == 401
        assert client.post("/api/v1/me/account/deletion/challenge").status_code == 401


def test_moderation_requires_authentication() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/moderation/reports").status_code == 401
