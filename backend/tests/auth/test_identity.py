from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity import api, security
from app.identity.models import AuditLog, User
from app.settings import Settings

PASSWORD = "document-workflow password"
EMAIL = "owner@example.com"


def authorize(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client: TestClient, email: str = EMAIL) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "organization": email,
        },
    )
    assert response.status_code == 202


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    assert response.headers["Cache-Control"] == "no-store"
    return str(response.json()["access_token"])


def verified(client: TestClient, deliveries: dict, email: str = EMAIL) -> str:
    register(client, email)
    response = client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]})
    assert response.status_code == 200
    return login(client, email)


def organization_id(client: TestClient, token: str) -> str:
    response = client.get("/auth/me", headers=authorize(token))
    assert response.status_code == 200
    return str(response.json()["organizations"][0]["id"])


def test_registration_verification_login_and_logout(client: TestClient, deliveries: dict) -> None:
    register(client)
    assert (
        client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 401
    )
    proof = {"token": deliveries[EMAIL, "verify"]}
    assert client.post("/auth/verify-email", json=proof).status_code == 200
    assert client.post("/auth/verify-email", json=proof).status_code == 401
    access = login(client)
    assert organization_id(client, access)
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me", headers=authorize(access)).status_code == 401
    assert client.post("/auth/refresh").status_code == 401


def test_refresh_rotation_and_replay_revocation(client: TestClient, deliveries: dict) -> None:
    verified(client, deliveries)
    initial = client.cookies.get(api.COOKIE)
    assert initial
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert client.cookies.get(api.COOKIE) != initial
    current_access = response.json()["access_token"]
    client.cookies.clear()
    client.cookies.set(api.COOKIE, initial)
    assert client.post("/auth/refresh").status_code == 401
    assert client.get("/auth/me", headers=authorize(current_access)).status_code == 401


def test_expired_and_invalid_signature_rejected(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
) -> None:
    access = verified(client, deliveries)
    sub, sid = security.decode_access(access, settings)
    now = security.utcnow()
    claims = {
        "sub": str(sub),
        "sid": str(sid),
        "iss": "documind",
        "aud": "documind-api",
        "iat": now - timedelta(minutes=12),
        "exp": now - timedelta(minutes=2),
    }
    expired = jwt.encode(claims, security.signing_key(settings), algorithm="HS256")
    claims.update(iat=now, exp=now + timedelta(minutes=2))
    invalid_signature = jwt.encode(claims, security.new_token(), algorithm="HS256")
    for token in (expired, invalid_signature):
        assert client.get("/auth/me", headers=authorize(token)).status_code == 401
    assert client.get("/auth/me", headers=authorize(access)).status_code == 200


def test_password_reset_revokes_sessions_and_consumes_token(
    client: TestClient,
    deliveries: dict,
) -> None:
    access = verified(client, deliveries)
    assert client.post("/auth/forgot-password", json={"email": EMAIL}).status_code == 202
    payload = {"token": deliveries[EMAIL, "reset"], "password": "different workflow password"}
    assert client.post("/auth/reset-password", json=payload).status_code == 200
    assert client.post("/auth/reset-password", json=payload).status_code == 401
    assert client.get("/auth/me", headers=authorize(access)).status_code == 401
    assert (
        client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 401
    )
    assert login(client, password=payload["password"])


def test_cross_tenant_and_role_permissions(client: TestClient, deliveries: dict) -> None:
    owner = verified(client, deliveries)
    owner_org = organization_id(client, owner)
    viewer_email = "other@example.com"
    member = verified(client, deliveries, viewer_email)
    member_org = organization_id(client, member)
    assert client.get(f"/organizations/{owner_org}", headers=authorize(member)).status_code == 403
    assert client.get(f"/organizations/{member_org}", headers=authorize(owner)).status_code == 403
    endpoint = f"/organizations/{owner_org}/members"
    payload = {"email": viewer_email, "role": "viewer"}
    assert client.put(endpoint, headers=authorize(member), json=payload).status_code == 403
    assert client.put(endpoint, headers=authorize(owner), json=payload).status_code == 200
    assert (
        client.get(f"/organizations/{owner_org}", headers=authorize(member)).json()["role"]
        == "viewer"
    )
    assert (
        client.get(f"/organizations/{member_org}", headers=authorize(member)).json()["role"]
        == "org_admin"
    )
    assert (
        client.put(
            endpoint, headers=authorize(member), json={**payload, "role": "org_admin"}
        ).status_code
        == 403
    )
    assert (
        client.put(endpoint, headers=authorize(owner), json={**payload, "email": EMAIL}).status_code
        == 409
    )
    assert (
        client.put(
            endpoint, headers=authorize(owner), json={**payload, "role": "super_admin"}
        ).status_code
        == 422
    )


def test_global_super_admin_and_audit(
    client: TestClient, deliveries: dict, database: Engine
) -> None:
    admin = verified(client, deliveries)
    member = verified(client, deliveries, "member@example.com")
    org = organization_id(client, member)
    assert client.get(f"/organizations/{org}", headers=authorize(admin)).status_code == 403
    with Session(database) as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        user.super_admin = True
        db.commit()
    assert (
        client.get(f"/organizations/{org}", headers=authorize(admin)).json()["role"]
        == "super_admin"
    )
    with Session(database) as db:
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"organization.created", "email.verified", "session.started"} <= actions


def test_rejects_cross_origin_cookie_requests(client: TestClient) -> None:
    assert (
        client.post("/auth/refresh", headers={"Origin": "https://example.com"}).status_code == 403
    )


def test_rate_limit_uses_redis(settings: Settings) -> None:
    settings.auth_rate_limit = 1
    request = Request({"type": "http", "path": f"/auth/test/{uuid4().hex}", "headers": []})
    api.limit(request, settings)
    with pytest.raises(HTTPException) as result:
        api.limit(request, settings)
    assert result.value.status_code == 429


def test_validation_response_omits_password(client: TestClient) -> None:
    supplied = "shortSecret"
    result = client.post(
        "/auth/register",
        json={
            "email": EMAIL,
            "password": supplied,
            "organization": "Accounting",
        },
    )
    assert result.status_code == 422
    assert supplied not in result.text


@pytest.mark.parametrize(
    ("role", "can_write", "can_approve"),
    [("finance_manager", False, True), ("accountant", True, False)],
)
def test_finance_and_accountant_permissions_differ_by_organization(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
    role: str,
    can_write: bool,
    can_approve: bool,
) -> None:
    settings.document_storage = tmp_path
    owner = verified(client, deliveries)
    email = "role-matrix@example.com"
    actor = verified(client, deliveries, email)
    scope = f"/organizations/{organization_id(client, owner)}"
    other_scope = f"/organizations/{organization_id(client, actor)}"
    owner_headers, actor_headers = authorize(owner), authorize(actor)
    assert client.get(f"{scope}/documents", headers=actor_headers).status_code == 403
    assert (
        client.put(
            f"{scope}/members", headers=owner_headers, json={"email": email, "role": role}
        ).status_code
        == 200
    )

    fixture = {"file": ("role.pdf", b"%PDF-1.7\nRole test fixture")}
    target = client.post(f"{scope}/documents", headers=owner_headers, files=fixture)
    assert target.status_code == 201
    document_id = UUID(target.json()["id"])
    with Session(database) as db:
        db.get_one(Document, document_id).status = "confirmed"
        db.commit()

    assert client.get(f"{scope}/documents/{document_id}", headers=actor_headers).status_code == 200
    assert (
        client.delete(f"{scope}/documents/{document_id}", headers=actor_headers).status_code == 403
    )
    assert client.get(f"{scope}/settings", headers=actor_headers).status_code == 403
    assert client.post(f"{scope}/documents", headers=actor_headers, files=fixture).status_code == (
        201 if can_write else 403
    )
    assert client.post(
        f"{scope}/documents/{document_id}/review/decision",
        headers=actor_headers,
        json={"action": "approve"},
    ).status_code == (200 if can_approve else 403)
    assert client.get(f"{scope}/reports/invoices/csv", headers=actor_headers).status_code == (
        200 if can_approve else 403
    )
    assert client.post(
        f"{scope}/purchasing/vendors", headers=actor_headers, json={"name": "Role test supplier"}
    ).status_code == (201 if can_approve else 403)
    assert client.get(f"{other_scope}/settings", headers=actor_headers).status_code == 200


def test_secure_refresh_cookie_uses_required_browser_attributes(client, deliveries, settings):
    register(client)
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[EMAIL, "verify"]}).status_code
        == 200
    )
    settings.cookie_secure = True
    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
