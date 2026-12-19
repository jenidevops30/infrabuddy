import pytest
from fastapi.testclient import TestClient

from agent.config import get_settings
from server import create_app


@pytest.fixture
def client(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "api_key", "test-secret-key")
    return TestClient(create_app())


def test_health_endpoint_remains_public(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_protected_route_requires_bearer_token(client):
    response = client.get("/openapi.json")
    assert response.status_code == 401


def test_protected_route_accepts_valid_bearer_token(client):
    response = client.get(
        "/openapi.json",
        headers={"Authorization": "Bearer test-secret-key"},
    )
    assert response.status_code == 200


def test_protected_route_fails_closed_without_configured_key(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "api_key", None)
    client = TestClient(create_app())
    response = client.get("/openapi.json")
    assert response.status_code == 503
