from fastapi.testclient import TestClient

from app.main import create_app
from tests.settings import fake_settings


def test_health_returns_200_with_status_ok() -> None:
    client = TestClient(create_app(fake_settings()))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
