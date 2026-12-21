from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.identity import api, security
from app.identity.models import AuditLog, EmailToken, LoginSession, Organization, RefreshToken, User
from app.settings import Settings

pytestmark = [pytest.mark.auth_matrix, pytest.mark.security, pytest.mark.api]

EMAIL = "auth-matrix@example.com"
PASSWORD = "synthetic workflow passphrase"
BASE = {"email": EMAIL, "password": PASSWORD, "organization": "Synthetic billing"}


def register(client: TestClient) -> None:
    response = client.post("/auth/register", json=BASE)
    assert response.json() == {"status": "accepted"}


def verified(client: TestClient, deliveries: dict) -> None:
    register(client)
    response = client.post("/auth/verify-email", json={"token": deliveries[EMAIL, "verify"]})
    assert response.json() == {"status": "verified"}


def login(client: TestClient) -> dict[str, str]:
    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize(
    ("name", "invalid"),
    [
        ("email", "not-an-email"),
        ("email", "person@localhost"),
        ("email", ""),
        ("email", None),
        ("password", "x" * 11),
        ("password", "x" * 129),
        ("password", 555555555555),
        ("organization", "    "),
        ("organization", "x" * 121),
        ("organization", None),
    ],
    ids=[
        "email-syntax",
        "email-local",
        "email-empty",
        "email-null",
        "weak",
        "password-long",
        "password-number",
        "org-spaces",
        "org-long",
        "org-null",
    ],
)
def test_auth_invalid_registration_rejects_without_persisting_input(
    client: TestClient, database: Engine, name: str, invalid: object
) -> None:
    response = client.post("/auth/register", json={**BASE, name: invalid})
    assert response.status_code == 422
    assert any(
        error["loc"][-1] == name and "input" not in error for error in response.json()["detail"]
    )
    with Session(database) as db:
        assert db.scalar(select(func.count(User.id))) == 0


@pytest.mark.parametrize("email", [EMAIL, EMAIL.upper()], ids=["identical", "case-folded"])
def test_auth_duplicate_registration_preserves_original_organization(
    client: TestClient, deliveries: dict, database: Engine, email: str
) -> None:
    register(client)
    original = deliveries[EMAIL, "verify"]
    duplicate = client.post(
        "/auth/register", json={**BASE, "email": email, "organization": "Other"}
    )
    assert duplicate.json() == {"status": "accepted"}
    assert deliveries[EMAIL, "verify"] == original
    with Session(database) as db:
        assert list(db.scalars(select(Organization.name))) == [BASE["organization"]]


@pytest.mark.parametrize("action", ["resend-verification", "forgot-password"])
def test_auth_unknown_address_creates_no_token(
    client: TestClient, database: Engine, deliveries: dict, action: str
) -> None:
    response = client.post(f"/auth/{action}", json={"email": EMAIL})
    assert response.json() == {"status": "accepted"}
    with Session(database) as db:
        assert db.scalar(select(func.count(EmailToken.digest))) == 0
    assert not deliveries


@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["expired", "at-expiry", "still-valid"])
def test_auth_verification_expiry_boundary_keeps_account_consistent(
    client: TestClient, deliveries: dict, database: Engine, monkeypatch, offset: int
) -> None:
    register(client)
    now = security.utcnow()
    monkeypatch.setattr(security, "utcnow", lambda: now)
    token = deliveries[EMAIL, "verify"]
    digest = security.token_digest(token)
    with Session(database) as db:
        db.get_one(EmailToken, digest).expires_at = now + timedelta(seconds=offset)
        db.commit()
    result = client.post("/auth/verify-email", json={"token": token})
    assert result.status_code == (200 if offset > 0 else 401)
    with Session(database) as db:
        assert db.scalar(select(User.verified)) is (offset > 0)
        assert (db.get(EmailToken, digest) is None) is (offset > 0)


@pytest.mark.parametrize(
    ("kind", "status"), [("malformed", 422), ("unissued", 401), ("reset-token", 401)]
)
def test_auth_wrong_verification_token_does_not_verify_account(
    client: TestClient, deliveries: dict, database: Engine, kind: str, status: int
) -> None:
    register(client)
    if kind == "reset-token":
        client.post("/auth/forgot-password", json={"email": EMAIL})
        token = deliveries[EMAIL, "reset"]
    else:
        token = "short" if kind == "malformed" else security.new_token()
    response = client.post("/auth/verify-email", json={"token": token})
    assert response.status_code == status
    with Session(database) as db:
        assert db.scalar(select(User.verified)) is False
        assert db.get(EmailToken, security.token_digest(deliveries[EMAIL, "verify"])) is not None


@pytest.mark.parametrize("kind", ["wrong-password", "unknown-user", "unverified", "empty-password"])
def test_auth_failed_login_creates_no_refresh_session(
    client: TestClient, deliveries: dict, database: Engine, kind: str
) -> None:
    if kind == "unverified":
        register(client)
    else:
        verified(client, deliveries)
    email = "somebody@example.com" if kind == "unknown-user" else EMAIL
    password = {"wrong-password": "different secret", "empty-password": ""}.get(kind, PASSWORD)
    result = client.post("/auth/login", json={"email": email, "password": password})
    assert result.status_code == (422 if kind == "empty-password" else 401)
    assert api.COOKIE not in result.cookies
    with Session(database) as db:
        assert db.scalar(select(func.count(LoginSession.id))) == 0


def test_auth_secure_login_stores_only_refresh_digest(
    client: TestClient, deliveries: dict, database: Engine, settings: Settings
) -> None:
    settings.cookie_secure = True
    verified(client, deliveries)
    response = client.post("/auth/login", json={"email": EMAIL.upper(), "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "secure", "samesite=strict"))
    assert response.json()["expires_in"] == security.ACCESS_SECONDS
    with Session(database) as db:
        raw = response.cookies[api.COOKIE]
        assert db.scalar(select(RefreshToken.digest)) == security.token_digest(raw)


@pytest.mark.parametrize("case", ["wrong-purpose", "expired", "weak", "rotated"])
def test_auth_invalid_reset_does_not_change_current_password(
    client: TestClient, deliveries: dict, database: Engine, case: str
) -> None:
    register(client)
    verify = deliveries[EMAIL, "verify"]
    client.post("/auth/verify-email", json={"token": verify})
    client.post("/auth/forgot-password", json={"email": EMAIL})
    raw = deliveries[EMAIL, "reset"]
    if case == "expired":
        with Session(database) as db:
            db.get_one(EmailToken, security.token_digest(raw)).expires_at = (
                security.utcnow() - timedelta(seconds=1)
            )
            db.commit()
    if case == "rotated":
        client.post("/auth/forgot-password", json={"email": EMAIL})
    result = client.post(
        "/auth/reset-password",
        json={
            "token": verify if case == "wrong-purpose" else raw,
            "password": "weak" if case == "weak" else "new synthetic password",
        },
    )
    assert result.status_code == (422 if case == "weak" else 401)
    assert login(client)["Authorization"].startswith("Bearer ")


@pytest.mark.parametrize("case", ["expired", "missing", "cross-site", "normal"])
def test_auth_refresh_boundary_keeps_session_and_token_consistent(
    client: TestClient, deliveries: dict, database: Engine, case: str
) -> None:
    verified(client, deliveries)
    initial = login(client)
    digest = security.token_digest(client.cookies[api.COOKIE])
    with Session(database) as db:
        if case == "expired":
            db.scalar(select(LoginSession)).expires_at = security.utcnow() - timedelta(seconds=1)
            db.commit()
    if case == "missing":
        client.cookies.clear()
    headers = {"Sec-Fetch-Site": "cross-site"} if case == "cross-site" else {}
    response = client.post("/auth/refresh", headers=headers)
    assert (
        response.status_code
        == {"normal": 200, "missing": 401, "cross-site": 403, "expired": 401}[case]
    )
    with Session(database) as db:
        assert (db.get_one(RefreshToken, digest).used_at is not None) is (case == "normal")
    assert client.get("/auth/me", headers=initial).status_code == (
        401 if case == "expired" else 200
    )


def test_auth_logout_repeatedly_records_only_one_session_end(
    client: TestClient, deliveries: dict, database: Engine
) -> None:
    verified(client, deliveries)
    headers = login(client)
    for _ in range(2):
        assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401
    with Session(database) as db:
        assert list(
            db.scalars(select(AuditLog.action).where(AuditLog.action == "session.ended"))
        ) == ["session.ended"]


@pytest.mark.parametrize("key", ["aud", "iss"])
def test_auth_signed_access_with_wrong_scope_rejects_token(
    client: TestClient, deliveries: dict, settings: Settings, key: str
) -> None:
    verified(client, deliveries)
    original = login(client)
    claims = jwt.decode(
        original["Authorization"].split()[1],
        security.signing_key(settings),
        algorithms=["HS256"],
        audience="documind-api",
    )
    claims[key] = "other.synthetic"
    scoped = jwt.encode(claims, security.signing_key(settings), algorithm="HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {scoped}"}).status_code == 401
    assert client.get("/auth/me", headers=original).json()["email"] == EMAIL


def test_auth_unsigned_fixture_cannot_create_a_bearer_session(
    client: TestClient, deliveries: dict, settings: Settings
) -> None:
    verified(client, deliveries)
    original = login(client)
    claims = jwt.decode(
        original["Authorization"].split()[1],
        security.signing_key(settings),
        algorithms=["HS256"],
        audience="documind-api",
    )
    unsigned = jwt.encode(claims, key="", algorithm="none")
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {unsigned}"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_auth_rate_limiter_separates_endpoints_and_returns_retry_interval(
    settings: Settings,
) -> None:
    settings.auth_rate_limit = 1
    path = f"/auth/synthetic/{uuid4().hex}"
    first = Request({"type": "http", "path": path, "headers": []})
    second = Request({"type": "http", "path": path + "/other", "headers": []})
    api.limit(first, settings)
    with pytest.raises(HTTPException) as error:
        api.limit(first, settings)
    assert error.value.status_code == 429 and error.value.headers == {"Retry-After": "60"}
    api.limit(second, settings)
