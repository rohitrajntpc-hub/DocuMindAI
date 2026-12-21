from fastapi.testclient import TestClient

from app.settings import Settings

EMAIL = "signup@example.com"
CREDENTIALS = {"email": EMAIL, "password": "synthetic signup passphrase"}


def test_simple_signup_signs_in_without_a_verification_email(
    client: TestClient, settings: Settings, deliveries: dict
) -> None:
    settings.auth_require_email_verification = False
    response = client.post("/auth/register", json=CREDENTIALS)
    assert response.status_code == 202
    assert response.json() == {"status": "ready"}
    assert not deliveries

    for _ in range(2):
        signed_in = client.post("/auth/login", json=CREDENTIALS)
        assert signed_in.status_code == 200
        assert "HttpOnly" in signed_in.headers["set-cookie"]
        profile = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {signed_in.json()['access_token']}"}
        )
        assert profile.status_code == 200
        assert profile.json()["email"] == EMAIL
        assert [(org["name"], org["role"]) for org in profile.json()["organizations"]] == [
            ("My workspace", "org_admin")
        ]
        assert client.post("/auth/logout").status_code == 204


def test_simple_signup_still_requires_verification_when_enabled(
    client: TestClient, settings: Settings, deliveries: dict
) -> None:
    settings.auth_require_email_verification = True
    response = client.post("/auth/register", json=CREDENTIALS)
    assert response.status_code == 202
    assert response.json() == {"status": "accepted"}
    assert client.post("/auth/login", json=CREDENTIALS).status_code == 401
    assert client.post(
        "/auth/verify-email", json={"token": deliveries[EMAIL, "verify"]}
    ).status_code == 200
    assert client.post("/auth/login", json=CREDENTIALS).status_code == 200
