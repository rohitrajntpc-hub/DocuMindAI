from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity import email, repository, security
from app.identity.models import (
    AuditLog,
    EmailToken,
    LoginSession,
    Membership,
    Organization,
    RefreshToken,
    User,
)
from app.identity.schemas import Credentials, MemberChange, Registration
from app.settings import Settings


class AuthError(Exception):
    pass


class MembershipError(Exception):
    pass


def audit(
    db: Session,
    actor: UUID,
    action: str,
    organization_id: UUID | None = None,
    target_id: UUID | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor, action=action, organization_id=organization_id, target_id=target_id
        )
    )


def issue_email_token(db: Session, user: User, purpose: str) -> str:
    db.execute(
        delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose)
    )
    token = security.new_token()
    duration = timedelta(hours=24) if purpose == "verify" else timedelta(minutes=30)
    db.add(
        EmailToken(
            digest=security.token_digest(token),
            user_id=user.id,
            purpose=purpose,
            expires_at=security.utcnow() + duration,
        )
    )
    return token


def register(
    db: Session, request: Registration, settings: Settings, *, send_verification: bool
) -> None:
    address = request.email.casefold()
    user = User(email=address, password_hash=security.hash_password(request.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return
    organization = Organization(name=request.organization)
    db.add(organization)
    db.flush()
    db.add(Membership(organization_id=organization.id, user_id=user.id, role_name="org_admin"))
    audit(db, user.id, "organization.created", organization.id)
    token = issue_email_token(db, user, "verify") if send_verification else None
    db.commit()
    if token is not None:
        email.deliver(settings, address, "verify", token)


def request_email(db: Session, address: str, purpose: str, settings: Settings) -> None:
    user = repository.user_for_email(db, address.casefold(), lock=True)
    if user is None or (purpose == "verify" and user.verified):
        return
    token = issue_email_token(db, user, purpose)
    db.commit()
    email.deliver(settings, address, purpose, token)


def redeem_email(
    db: Session,
    token: str,
    purpose: str,
    apply: Callable[[User], None],
) -> None:
    digest = security.token_digest(token)
    user_id = db.scalar(select(EmailToken.user_id).where(EmailToken.digest == digest))
    user = db.get(User, user_id, with_for_update=True) if user_id else None
    record = db.get(EmailToken, digest, with_for_update=True)
    if user is None or record is None or record.purpose != purpose:
        raise AuthError("Invalid or expired email link")
    if record.expires_at <= security.utcnow():
        raise AuthError("Invalid or expired email link")
    apply(user)
    db.delete(record)
    audit(db, user.id, "email.verified" if purpose == "verify" else "password.reset")
    db.commit()


def verify_email(db: Session, token: str) -> None:
    def mark_verified(user: User) -> None:
        user.verified = True

    redeem_email(db, token, "verify", mark_verified)


def reset_password(db: Session, token: str, password: str) -> None:
    def replace_password(user: User) -> None:
        user.password_hash = security.hash_password(password)
        db.execute(
            update(LoginSession)
            .where(LoginSession.user_id == user.id, LoginSession.revoked_at.is_(None))
            .values(revoked_at=security.utcnow())
        )

    redeem_email(db, token, "reset", replace_password)


def issue_refresh(db: Session, login_session: LoginSession) -> str:
    raw = security.new_token()
    db.add(RefreshToken(digest=security.token_digest(raw), session_id=login_session.id))
    return raw


def may_sign_in(user: User, settings: Settings) -> bool:
    return user.verified or (not settings.auth_require_email_verification and not user.super_admin)


def login(db: Session, request: Credentials, settings: Settings) -> tuple[LoginSession, str]:
    user = repository.user_for_email(db, request.email.casefold(), lock=True)
    if not security.verify_password(request.password, user.password_hash if user else None):
        raise AuthError("Invalid credentials")
    if user is None or not may_sign_in(user, settings):
        raise AuthError("Invalid credentials or email not verified")
    login_session = LoginSession(
        user_id=user.id,
        expires_at=security.utcnow() + timedelta(days=security.SESSION_DAYS),
    )
    db.add(login_session)
    db.flush()
    secret = issue_refresh(db, login_session)
    audit(db, user.id, "session.started")
    db.commit()
    return login_session, secret


def refresh_session(db: Session, raw: str, *, revoke: bool = False) -> tuple[LoginSession, str]:
    digest = security.token_digest(raw)
    session_id = db.scalar(select(RefreshToken.session_id).where(RefreshToken.digest == digest))
    login_session = db.get(LoginSession, session_id, with_for_update=True) if session_id else None
    token = db.get(RefreshToken, digest)
    now = security.utcnow()
    if (
        login_session is None
        or token is None
        or login_session.revoked_at is not None
        or login_session.expires_at <= now
    ):
        raise AuthError("Invalid or expired session")
    if revoke or token.used_at is not None:
        login_session.revoked_at = now
        audit(db, login_session.user_id, "session.ended" if revoke else "session.token_reused")
        db.commit()
        if not revoke:
            raise AuthError("Invalid or expired session")
        return login_session, ""
    token.used_at = now
    secret = issue_refresh(db, login_session)
    db.commit()
    return login_session, secret


def change_membership(
    db: Session,
    organization_id: UUID,
    actor: User,
    request: MemberChange,
) -> Membership:
    db.get(Organization, organization_id, with_for_update=True)
    actor_membership = repository.membership_for(db, organization_id, actor.id)
    if not actor.super_admin and (
        actor_membership is None
        or not repository.role_allows(db, actor_membership, "members:write")
    ):
        raise MembershipError("Permission denied")
    user = repository.user_for_email(db, request.email.casefold())
    if user is None or not user.verified:
        raise MembershipError("Verified user required")
    membership = repository.membership_for(db, organization_id, user.id)
    if membership is None:
        membership = Membership(organization_id=organization_id, user_id=user.id)
        db.add(membership)
    if membership.role_name == "org_admin" and request.role != "org_admin":
        another = db.scalar(
            select(Membership.user_id)
            .where(
                Membership.organization_id == organization_id,
                Membership.role_name == "org_admin",
                Membership.user_id != user.id,
            )
            .limit(1)
        )
        if another is None:
            raise MembershipError("An organization must retain an administrator")
    membership.role_name = request.role
    audit(db, actor.id, "membership.changed", organization_id, user.id)
    db.commit()
    return membership
