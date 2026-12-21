from datetime import timedelta

from fastapi.testclient import TestClient
from test_tenant_and_files import account

from app.identity import api, security
from app.settings import Settings


def test_modified_access_token_is_rejected(client: TestClient, deliveries: dict) -> None:
    _, headers = account(client, deliveries, "modified-token@example.com")
    token = headers["Authorization"].removeprefix("Bearer ")
    header, claims, signature = token.split(".")
    substitute = "B" if signature.startswith("A") else "A"
    changed = f"{header}.{claims}.{substitute}{signature[1:]}"
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {changed}"}).status_code == 401
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_expired_access_token_is_rejected(
    client: TestClient, deliveries: dict, settings: Settings, monkeypatch
) -> None:
    _, headers = account(client, deliveries, "expiry-token@example.com")
    token = headers["Authorization"].removeprefix("Bearer ")
    user, session = security.decode_access(token, settings)
    issued = security.utcnow() - timedelta(seconds=security.ACCESS_SECONDS + 60)
    with monkeypatch.context() as context:
        context.setattr(security, "utcnow", lambda: issued)
        expired = security.encode_access(user, session, settings)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_reused_refresh_token_revokes_rotated_session(client: TestClient, deliveries: dict) -> None:
    account(client, deliveries, "replayed-refresh@example.com")
    original = client.cookies.get(api.COOKIE)
    assert original
    refreshed = client.post("/auth/refresh")
    assert refreshed.status_code == 200
    assert client.cookies.get(api.COOKIE) != original
    token = refreshed.json()["access_token"]
    client.cookies.clear()
    client.cookies.set(api.COOKIE, original)
    assert client.post("/auth/refresh").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
