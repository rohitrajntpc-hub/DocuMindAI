from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.settings import Settings

_PASSWORDS = PasswordHasher()
_DUMMY_HASH = _PASSWORDS.hash(token_urlsafe(32))
ACCESS_SECONDS = 600
SESSION_DAYS = 14


def utcnow() -> datetime:
    return datetime.now(UTC)


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def new_token() -> str:
    return token_urlsafe(32)


def hash_password(password: str) -> str:
    return _PASSWORDS.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    try:
        return _PASSWORDS.verify(encoded or _DUMMY_HASH, password) and encoded is not None
    except VerifyMismatchError:
        return False


def signing_key(config: Settings) -> str:
    key = config.jwt_secret.get_secret_value()
    if len(key.encode()) < 32:
        raise ValueError("JWT_SECRET must be at least 32 bytes")
    return key


def encode_access(user_id: UUID, session_id: UUID, config: Settings) -> str:
    now = utcnow()
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_SECONDS),
            "iss": "documind",
            "aud": "documind-api",
        },
        signing_key(config),
        algorithm="HS256",
    )


def decode_access(token: str, config: Settings) -> tuple[UUID, UUID]:
    claims = jwt.decode(
        token,
        signing_key(config),
        algorithms=["HS256"],
        issuer="documind",
        audience="documind-api",
        options={"require": ["sub", "sid", "iat", "exp"]},
    )
    return UUID(claims["sub"]), UUID(claims["sid"])
