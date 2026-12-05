import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import status
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import (
    UserRole,
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionPublic,
    UpdateProfileRequest,
    UserPublic,
)
from app.services.email_service import EmailService


@dataclass(frozen=True)
class AuthTokens:
    access_token: str
    refresh_token: str
    csrf_token: str
    session_id: str


def _to_user_public(doc: dict[str, Any]) -> UserPublic:
    locale = "gu" if doc.get("preferred_locale") == "gu" else "en"
    return UserPublic(
        id=str(doc["_id"]),
        full_name=str(doc["full_name"]),
        email=str(doc["email"]),
        role=UserRole(str(doc["role"])),
        email_verified=bool(doc.get("email_verified", False)),
        preferred_locale=locale,
        created_at=doc["created_at"],
    )


class AuthService:
    """Handles authentication, token rotation, sessions, verification, and profile."""

    def __init__(
        self,
        repo: AuthRepository,
        email_service: EmailService,
        settings: Settings,
    ) -> None:
        self._repo = repo
        self._email = email_service
        self._settings = settings

    async def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[UserPublic, bool]:
        validate_password_strength(payload.password)

        existing = await self._repo.find_user_by_email(payload.email)
        if existing is not None:
            raise AppException(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email already exists",
                status_code=status.HTTP_409_CONFLICT,
            )

        password_hash = hash_password(payload.password)
        try:
            user_doc = await self._repo.create_user(
                full_name=payload.full_name,
                email=payload.email,
                password_hash=password_hash,
                role=UserRole.USER,
                email_verified=False,
            )
        except DuplicateKeyError as exc:
            raise AppException(
                code="EMAIL_ALREADY_REGISTERED",
                message="An account with this email already exists",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

        raw_verify_token = generate_opaque_token()
        await self._repo.create_email_verification_token(
            user_id=user_doc["_id"],
            token_hash=hash_token(raw_verify_token),
            expires_at=datetime.now(UTC)
            + timedelta(hours=self._settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )
        delivery = await self._email.send_verification_email(
            to_email=str(user_doc["email"]),
            raw_token=raw_verify_token,
        )

        await self._repo.record_audit_log(
            user_id=user_doc["_id"],
            action="user_registered",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"email_delivery_sent": delivery.sent},
        )
        return _to_user_public(user_doc), delivery.sent

    async def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[UserPublic, AuthTokens]:
        user_doc = await self._repo.find_user_by_email(payload.email)
        if user_doc is None or not verify_password(
            payload.password, str(user_doc["password_hash"])
        ):
            await self._repo.record_audit_log(
                user_id=user_doc["_id"] if user_doc else None,
                action="login_failed",
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if not bool(user_doc.get("is_active", True)):
            raise AppException(
                code="ACCOUNT_DISABLED",
                message="Account is disabled",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        raw_refresh = generate_opaque_token()
        family_id = uuid.uuid4().hex
        expires_at = datetime.now(UTC) + timedelta(days=self._settings.REFRESH_TOKEN_EXPIRE_DAYS)
        session_doc = await self._repo.create_session(
            user_id=user_doc["_id"],
            token_hash=hash_token(raw_refresh),
            family_id=family_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        session_id = str(session_doc["_id"])
        access_token = create_access_token(
            user_id=str(user_doc["_id"]),
            role=UserRole(str(user_doc["role"])),
            session_id=session_id,
            settings=self._settings,
        )
        csrf_token = generate_opaque_token()

        await self._repo.record_audit_log(
            user_id=user_doc["_id"],
            action="login_success",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"session_id": session_id},
        )

        return _to_user_public(user_doc), AuthTokens(
            access_token=access_token,
            refresh_token=raw_refresh,
            csrf_token=csrf_token,
            session_id=session_id,
        )

    async def refresh(
        self,
        raw_refresh_token: str | None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[UserPublic, AuthTokens]:
        if not raw_refresh_token:
            raise AppException(
                code="MISSING_REFRESH_TOKEN",
                message="Refresh token is required",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        incoming_hash = hash_token(raw_refresh_token)
        session_doc = await self._repo.find_session_by_token_hash(incoming_hash)
        if session_doc is None:
            raise AppException(
                code="INVALID_REFRESH_TOKEN",
                message="Invalid or expired refresh token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if session_doc.get("revoked_at") is not None:
            await self._repo.revoke_session_family(str(session_doc["family_id"]))
            await self._repo.record_audit_log(
                user_id=session_doc["user_id"],
                action="refresh_token_reuse_detected",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"family_id": str(session_doc["family_id"])},
            )
            raise AppException(
                code="REFRESH_TOKEN_REUSED",
                message="Session invalidated due to token reuse",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        expires_at = session_doc["expires_at"]
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            raise AppException(
                code="REFRESH_TOKEN_EXPIRED",
                message="Refresh token has expired",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        new_raw_refresh = generate_opaque_token()
        new_expires_at = datetime.now(UTC) + timedelta(
            days=self._settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        rotated = await self._repo.rotate_session_token(
            session_id=session_doc["_id"],
            expected_token_hash=incoming_hash,
            new_token_hash=hash_token(new_raw_refresh),
            new_expires_at=new_expires_at,
        )
        if rotated is None:
            raise AppException(
                code="REFRESH_CONFLICT",
                message="Refresh token has already been rotated",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user_doc = await self._repo.find_user_by_id(session_doc["user_id"])
        if user_doc is None or not bool(user_doc.get("is_active", True)):
            raise AppException(
                code="USER_UNAVAILABLE",
                message="User account is unavailable",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        session_id = str(rotated["_id"])
        access_token = create_access_token(
            user_id=str(user_doc["_id"]),
            role=UserRole(str(user_doc["role"])),
            session_id=session_id,
            settings=self._settings,
        )
        return _to_user_public(user_doc), AuthTokens(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            csrf_token=generate_opaque_token(),
            session_id=session_id,
        )

    async def logout(
        self,
        *,
        user_id: ObjectId,
        session_id: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        if ObjectId.is_valid(session_id):
            await self._repo.revoke_session(session_id=ObjectId(session_id), user_id=user_id)
        await self._repo.record_audit_log(
            user_id=user_id,
            action="logout",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"session_id": session_id},
        )

    async def logout_all(
        self,
        *,
        user_id: ObjectId,
        ip_address: str | None,
        user_agent: str | None,
    ) -> int:
        revoked_count = await self._repo.revoke_all_user_sessions(user_id)
        await self._repo.record_audit_log(
            user_id=user_id,
            action="logout_all",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"revoked_sessions": revoked_count},
        )
        return revoked_count

    async def verify_email(
        self,
        raw_token: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        token_doc = await self._repo.consume_email_verification_token(hash_token(raw_token))
        if token_doc is None:
            raise AppException(
                code="INVALID_VERIFICATION_TOKEN",
                message="Verification token is invalid or expired",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        await self._repo.mark_email_verified(user_id=token_doc["user_id"])
        await self._repo.record_audit_log(
            user_id=token_doc["user_id"],
            action="email_verified",
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def resend_verification(
        self,
        email: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> bool:
        user_doc = await self._repo.find_user_by_email(email)
        if user_doc is None or bool(user_doc.get("email_verified", False)):
            return False

        raw_token = generate_opaque_token()
        await self._repo.create_email_verification_token(
            user_id=user_doc["_id"],
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(hours=self._settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )
        delivery = await self._email.send_verification_email(
            to_email=str(user_doc["email"]),
            raw_token=raw_token,
        )
        await self._repo.record_audit_log(
            user_id=user_doc["_id"],
            action="verification_resent",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"email_delivery_sent": delivery.sent},
        )
        return delivery.sent

    async def forgot_password(
        self,
        email: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> bool:
        user_doc = await self._repo.find_user_by_email(email)
        if user_doc is None:
            return False

        raw_token = generate_opaque_token()
        await self._repo.create_password_reset_token(
            user_id=user_doc["_id"],
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(minutes=self._settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        delivery = await self._email.send_password_reset_email(
            to_email=str(user_doc["email"]),
            raw_token=raw_token,
        )
        await self._repo.record_audit_log(
            user_id=user_doc["_id"],
            action="password_reset_requested",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"email_delivery_sent": delivery.sent},
        )
        return delivery.sent

    async def reset_password(
        self,
        payload: ResetPasswordRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        validate_password_strength(payload.new_password)
        token_doc = await self._repo.consume_password_reset_token(hash_token(payload.token))
        if token_doc is None:
            raise AppException(
                code="INVALID_RESET_TOKEN",
                message="Password reset token is invalid or expired",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        new_hash = hash_password(payload.new_password)
        await self._repo.update_user_password(user_id=token_doc["user_id"], password_hash=new_hash)
        await self._repo.revoke_all_user_sessions(token_doc["user_id"])
        await self._repo.record_audit_log(
            user_id=token_doc["user_id"],
            action="password_reset_completed",
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def change_password(
        self,
        *,
        user_doc: dict[str, Any],
        payload: ChangePasswordRequest,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        if not verify_password(payload.current_password, str(user_doc["password_hash"])):
            raise AppException(
                code="INVALID_CURRENT_PASSWORD",
                message="Current password is incorrect",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        validate_password_strength(payload.new_password)
        new_hash = hash_password(payload.new_password)
        await self._repo.update_user_password(user_id=user_doc["_id"], password_hash=new_hash)
        await self._repo.revoke_all_user_sessions(user_doc["_id"])
        await self._repo.record_audit_log(
            user_id=user_doc["_id"],
            action="password_changed",
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def get_profile(self, user_doc: dict[str, Any]) -> UserPublic:
        return _to_user_public(user_doc)

    async def update_profile(
        self,
        *,
        user_id: ObjectId,
        payload: UpdateProfileRequest,
    ) -> UserPublic:
        updated = await self._repo.update_user_profile(
            user_id=user_id,
            full_name=payload.full_name,
            preferred_locale=payload.preferred_locale,
        )
        if updated is None:
            raise AppException(
                code="USER_NOT_FOUND",
                message="User not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _to_user_public(updated)

    async def list_sessions(
        self,
        *,
        user_id: ObjectId,
        current_session_id: str,
    ) -> list[SessionPublic]:
        docs = await self._repo.list_active_sessions(user_id)
        return [
            SessionPublic(
                id=str(doc["_id"]),
                user_agent=doc.get("user_agent"),
                ip_address=doc.get("ip_address"),
                created_at=doc["created_at"],
                last_used_at=doc["last_used_at"],
                expires_at=doc["expires_at"],
                is_current=str(doc["_id"]) == current_session_id,
            )
            for doc in docs
        ]

    async def revoke_session(
        self,
        *,
        user_id: ObjectId,
        session_id: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        if not ObjectId.is_valid(session_id):
            raise AppException(
                code="SESSION_NOT_FOUND",
                message="Session not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        revoked = await self._repo.revoke_session(
            session_id=ObjectId(session_id),
            user_id=user_id,
        )
        if not revoked:
            raise AppException(
                code="SESSION_NOT_FOUND",
                message="Session not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await self._repo.record_audit_log(
            user_id=user_id,
            action="session_revoked",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"revoked_session_id": session_id},
        )
