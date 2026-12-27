from app.main import app
from fastapi.testclient import TestClient


def test_liveness_does_not_depend_on_database() -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "live"}
