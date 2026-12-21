import logging
from collections.abc import Callable
from functools import lru_cache
from hashlib import sha256
from smtplib import SMTPException
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity import repository, security, service
from app.identity.models import LoginSession, Membership, Organization, User
from app.identity.schemas import (
    AccessToken,
    Credentials,
    EmailInput,
    MemberChange,
    MemberView,
    OrganizationView,
    PasswordReset,
    Registration,
    UserView,
    Verification,
)
from app.settings import Settings

router = APIRouter()
LOGGER = logging.getLogger(__name__)
COOKIE = "documind_refresh"
BEARER = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def config() -> Settings:
    return Settings()


Db = Annotated[Session, Depends(repository.get_db)]
Config = Annotated[Settings, Depends(config)]


@lru_cache(maxsize=4)
def redis_client(url: str) -> Redis:
    return Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)


def limit(request: Request, settings: Config) -> None:
    identity = request.client.host if request.client else "unknown"
    scope = sha256(f"{request.url.path}|{identity}".encode()).hexdigest()
    script = """
    local count = redis.call('INCR', KEYS[1])
    if count == 1 then redis.call('EXPIRE', KEYS[1], 60) end
    return count
    """
    try:
        count = redis_client(settings.redis_url).eval(script, 1, f"documind:auth:{scope}")
    except RedisError as exc:
        raise HTTPException(503, "Authentication temporarily unavailable") from exc
    if int(count) > settings.auth_rate_limit:
        raise HTTPException(429, "Too many attempts", headers={"Retry-After": "60"})


def check_auth_settings(settings: Config) -> None:
    try:
        security.signing_key(settings)
    except ValueError as exc:
        raise HTTPException(503, "Authentication temporarily unavailable") from exc


def origin_check(request: Request, settings: Config) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in settings.cors_origins:
        raise HTTPException(403, "Origin denied")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Origin denied")


def accepted(action: Callable[[], None]) -> dict[str, str]:
    try:
        action()
    except (OSError, SMTPException):
        LOGGER.warning("Authentication email delivery unavailable")
    return {"status": "accepted"}


def access(
    response: Response,
    session: LoginSession,
    raw: str,
    settings: Settings,
) -> AccessToken:
    remaining = max(0, int((session.expires_at - security.utcnow()).total_seconds()))
    response.set_cookie(
        COOKIE,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        max_age=remaining,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(
        access_token=security.encode_access(session.user_id, session.id, settings),
        expires_in=security.ACCESS_SECONDS,
    )


auth = APIRouter(
    prefix="/auth",
    tags=["auth"],
    dependencies=[Depends(check_auth_settings), Depends(limit), Depends(origin_check)],
)


@auth.post("/register", status_code=202)
def register(body: Registration, db: Db, settings: Config) -> dict[str, str]:
    if settings.auth_require_email_verification or "organization" in body.model_fields_set:
        return accepted(lambda: service.register(db, body, settings, send_verification=True))
    service.register(db, body, settings, send_verification=False)
    return {"status": "ready"}


@auth.post("/resend-verification", status_code=202)
def resend(body: EmailInput, db: Db, settings: Config) -> dict[str, str]:
    return accepted(lambda: service.request_email(db, body.email, "verify", settings))


@auth.post("/verify-email")
def verify_email(body: Verification, db: Db) -> dict[str, str]:
    service.verify_email(db, body.token)
    return {"status": "verified"}


@auth.post("/forgot-password", status_code=202)
def forgot(body: EmailInput, db: Db, settings: Config) -> dict[str, str]:
    return accepted(lambda: service.request_email(db, body.email, "reset", settings))


@auth.post("/reset-password")
def reset(body: PasswordReset, db: Db) -> dict[str, str]:
    service.reset_password(db, body.token, body.password)
    return {"status": "updated"}


@auth.post("/login")
def login(body: Credentials, response: Response, db: Db, settings: Config) -> AccessToken:
    session, raw = service.login(db, body, settings)
    return access(response, session, raw, settings)


@auth.post("/refresh")
def refresh(request: Request, response: Response, db: Db, settings: Config) -> AccessToken:
    session, raw = service.refresh_session(db, request.cookies.get(COOKIE, ""))
    return access(response, session, raw, settings)


@auth.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Db, settings: Config) -> None:
    try:
        service.refresh_session(db, request.cookies.get(COOKIE, ""), revoke=True)
    except service.AuthError:
        pass
    response.delete_cookie(COOKIE, httponly=True, secure=settings.cookie_secure, samesite="strict")


def require_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
    db: Db,
    settings: Config,
) -> User:
    invalid = HTTPException(
        401, "Invalid or expired access token", headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise invalid
    try:
        user_id, session_id = security.decode_access(credentials.credentials, settings)
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError) as exc:
        raise invalid from exc
    login_session = db.get(LoginSession, session_id)
    if (
        login_session is None
        or login_session.user_id != user_id
        or login_session.revoked_at is not None
        or login_session.expires_at <= security.utcnow()
    ):
        raise invalid
    user = db.get(User, user_id)
    if user is None or not service.may_sign_in(user, settings):
        raise invalid
    return user


CurrentUser = Annotated[User, Depends(require_user)]


def require_permission(permission: str) -> Callable[..., User]:
    def check(organization_id: UUID, db: Db, user: CurrentUser) -> User:
        membership = repository.membership_for(db, organization_id, user.id)
        if not user.super_admin and (
            membership is None or not repository.role_allows(db, membership, permission)
        ):
            raise HTTPException(403, "Permission denied")
        if db.get(Organization, organization_id) is None:
            raise HTTPException(404, "Organization not found")
        repository.scope_tenant(db, organization_id)
        return user

    return check


@router.get("/auth/me", response_model=UserView)
def me(db: Db, user: CurrentUser) -> UserView:
    rows = db.execute(
        select(Organization, Membership.role_name)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user.id)
        .order_by(Organization.name, Organization.id)
    )
    return UserView(
        id=user.id,
        email=user.email,
        super_admin=user.super_admin,
        organizations=[OrganizationView(id=org.id, name=org.name, role=role) for org, role in rows],
    )


@router.get("/organizations/{organization_id}", response_model=OrganizationView)
def organization(
    organization_id: UUID,
    db: Db,
    user: Annotated[User, Depends(require_permission("organization:read"))],
) -> OrganizationView:
    org = db.get_one(Organization, organization_id)
    membership = repository.membership_for(db, organization_id, user.id)
    role = "super_admin" if user.super_admin else membership.role_name if membership else ""
    return OrganizationView(id=org.id, name=org.name, role=role)


@router.put("/organizations/{organization_id}/members", response_model=MemberView)
def change_member(
    organization_id: UUID,
    body: MemberChange,
    db: Db,
    user: Annotated[User, Depends(require_permission("members:write"))],
) -> MemberView:
    membership = service.change_membership(db, organization_id, user, body)
    return MemberView.model_validate({"user_id": membership.user_id, "role": membership.role_name})


router.include_router(auth)
