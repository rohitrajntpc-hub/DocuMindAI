import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.settings import Settings


def test_api_response_sets_release_security_headers():
    response = TestClient(app).get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize(
    "overrides",
    [
        {"jwt_secret": ""},
        {"postgres_password": ""},
        {"cookie_secure": False},
        {"cors_origins": ["*"]},
        {"public_web_url": "http://qa.example.test"},
    ],
)
def test_production_configuration_refuses_insecure_defaults(overrides):
    config = dict(
        app_environment="production",
        jwt_secret="fixture-strong-key-for-config-check-only",
        postgres_password="fixture-postgres-password-for-verification",
        public_web_url="https://qa.example.test",
        cors_origins=["https://qa.example.test"],
        cookie_secure=True,
    )
    Settings(_env_file=None, **config)
    with pytest.raises(ValidationError) as denied:
        Settings(_env_file=None, **(config | overrides))
    assert "fixture-postgres-password" not in str(denied.value)


def test_unexpected_error_does_not_return_stack_or_internal_message(monkeypatch):
    def unexpected():
        raise RuntimeError("synthetic-internal-marker")

    monkeypatch.setattr("app.main.engine", unexpected)
    response = TestClient(app, raise_server_exceptions=False).get("/ready")
    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert "synthetic-internal-marker" not in response.text
