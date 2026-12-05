from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.core.security import UserRole, normalize_email


class AuthRepository:
    """User-scoped MongoDB repository for users, sessions, tokens, and audit logs."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._users = database["users"]
        self._sessions = database["sessions"]
        self._email_tokens = database["email_verification_tokens"]
        self._reset_tokens = database["password_reset_tokens"]
        self._audit = database["audit_logs"]

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        return await self._users.find_one({"email_normalized": normalize_email(email)})

    async def find_user_by_id(self, user_id: ObjectId) -> dict[str, Any] | None:
        return await self._users.find_one({"_id": user_id})

    async def create_user(
        self,
        *,
        full_name: str,
        email: str,
        password_hash: str,
        role: UserRole,
        email_verified: bool,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        doc: dict[str, Any] = {
            "full_name": full_name.strip(),
            "email": email.strip(),
            "email_normalized": normalize_email(email),
            "password_hash": password_hash,
            "role": role.value,
            "email_verified": email_verified,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        result = await self._users.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def update_user_profile(
        self,
        *,
        user_id: ObjectId,
        full_name: str | None = None,
        preferred_locale: str | None = None,
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        updates: dict[str, Any] = {"updated_at": now}
        if full_name is not None:
            updates["full_name"] = full_name.strip()
        if preferred_locale is not None:
            updates["preferred_locale"] = preferred_locale
            await self._db["user_settings"].update_one(
                {"user_id": user_id},
                {"$set": {"preferred_locale": preferred_locale, "updated_at": now}},
            )
        return await self._users.find_one_and_update(
            {"_id": user_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def update_user_password(self, *, user_id: ObjectId, password_hash: str) -> None:
        await self._users.update_one(
            {"_id": user_id},
            {"$set": {"password_hash": password_hash, "updated_at": datetime.now(UTC)}},
        )

    async def mark_email_verified(self, *, user_id: ObjectId) -> None:
        await self._users.update_one(
            {"_id": user_id},
            {"$set": {"email_verified": True, "updated_at": datetime.now(UTC)}},
        )

    async def create_session(
        self,
        *,
        user_id: ObjectId,
        token_hash: str,
        family_id: str,
        expires_at: datetime,
        user_agent: str | None,
        ip_address: str | None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "token_hash": token_hash,
            "family_id": family_id,
            "expires_at": expires_at,
            "revoked_at": None,
            "user_agent": user_agent,
            "ip_address": ip_address,
            "created_at": now,
            "last_used_at": now,
        }
        result = await self._sessions.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def find_session_by_token_hash(self, token_hash: str) -> dict[str, Any] | None:
        return await self._sessions.find_one({"token_hash": token_hash})

    async def find_active_session_by_id(
        self,
        *,
        session_id: ObjectId,
        user_id: ObjectId,
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        return await self._sessions.find_one(
            {
                "_id": session_id,
                "user_id": user_id,
                "revoked_at": None,
                "expires_at": {"$gt": now},
            }
        )

    async def rotate_session_token(
        self,
        *,
        session_id: ObjectId,
        expected_token_hash: str,
        new_token_hash: str,
        new_expires_at: datetime,
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        return await self._sessions.find_one_and_update(
            {
                "_id": session_id,
                "token_hash": expected_token_hash,
                "revoked_at": None,
                "expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "token_hash": new_token_hash,
                    "expires_at": new_expires_at,
                    "last_used_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def revoke_session(self, *, session_id: ObjectId, user_id: ObjectId) -> bool:
        result = await self._sessions.update_one(
            {"_id": session_id, "user_id": user_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )
        return result.modified_count > 0

    async def revoke_session_family(self, family_id: str) -> None:
        await self._sessions.update_many(
            {"family_id": family_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )

    async def revoke_all_user_sessions(self, user_id: ObjectId) -> int:
        result = await self._sessions.update_many(
            {"user_id": user_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )
        return result.modified_count

    async def list_active_sessions(self, user_id: ObjectId) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        cursor = self._sessions.find(
            {"user_id": user_id, "revoked_at": None, "expires_at": {"$gt": now}}
        ).sort("last_used_at", -1)
        return await cursor.to_list(length=50)

    async def create_email_verification_token(
        self,
        *,
        user_id: ObjectId,
        token_hash: str,
        expires_at: datetime,
    ) -> None:
        await self._email_tokens.delete_many({"user_id": user_id, "used_at": None})
        await self._email_tokens.insert_one(
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "expires_at": expires_at,
                "used_at": None,
                "created_at": datetime.now(UTC),
            }
        )

    async def consume_email_verification_token(self, token_hash: str) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        return await self._email_tokens.find_one_and_update(
            {
                "token_hash": token_hash,
                "used_at": None,
                "expires_at": {"$gt": now},
            },
            {"$set": {"used_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    async def create_password_reset_token(
        self,
        *,
        user_id: ObjectId,
        token_hash: str,
        expires_at: datetime,
    ) -> None:
        await self._reset_tokens.delete_many({"user_id": user_id, "used_at": None})
        await self._reset_tokens.insert_one(
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "expires_at": expires_at,
                "used_at": None,
                "created_at": datetime.now(UTC),
            }
        )

    async def consume_password_reset_token(self, token_hash: str) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        return await self._reset_tokens.find_one_and_update(
            {
                "token_hash": token_hash,
                "used_at": None,
                "expires_at": {"$gt": now},
            },
            {"$set": {"used_at": now}},
            return_document=ReturnDocument.AFTER,
        )

    async def record_audit_log(
        self,
        *,
        user_id: ObjectId | None,
        action: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await self._audit.insert_one(
            {
                "user_id": user_id,
                "action": action,
                "ip_address": ip_address,
                "user_agent": user_agent,
                "metadata": metadata or {},
                "created_at": datetime.now(UTC),
            }
        )
