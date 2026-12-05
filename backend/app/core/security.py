import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppException


class UserRole(StrEnum):
    """Authoritative application user roles."""

    OWNER = "OWNER"
    ADMIN = "ADMIN"
    USER = "USER"


_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
)

_PASSWORD_SPECIAL_RE = re.compile(r"[^A-Za-z0-9]")


def normalize_email(email: str) -> str:
    """Normalize an email address for case-insensitive uniqueness."""
    return email.strip().lower()


def validate_password_strength(password: str) -> None:
    """Enforce strong password requirements."""
    errors: list[str] = []
    if len(password) < 10:
        errors.append("at least 10 characters")
    if not any(ch.isupper() for ch in password):
        errors.append("one uppercase letter")
    if not any(ch.islower() for ch in password):
        errors.append("one lowercase letter")
    if not any(ch.isdigit() for ch in password):
        errors.append("one digit")
    if not _PASSWORD_SPECIAL_RE.search(password):
        errors.append("one special character")

    if errors:
        raise AppException(
            code="WEAK_PASSWORD",
            message=f"Password must contain {', '.join(errors)}.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_opaque_token() -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw token for safe DB storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: str,
    role: UserRole,
    session_id: str,
    settings: Settings,
) -> str:
    """Create a signed short-lived JWT access token."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role.value,
        "sid": session_id,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "role", "sid", "type", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppException(
            code="TOKEN_EXPIRED",
            message="Access token has expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if payload.get("type") != "access":
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid token type",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload
