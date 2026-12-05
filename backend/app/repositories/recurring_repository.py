from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError


class RecurringRepository:
    """User-scoped repository for unified recurring rules, occurrences, jobs, and alerts."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._rules = database["recurring_transactions"]
        self._occurrences = database["recurring_occurrences"]
        self._jobs = database["automation_jobs"]
        self._notifications = database["notification_events"]
        self._transactions = database["transactions"]
        self._categories = database["categories"]
        self._accounts = database["accounts"]
        self._settings = database["user_settings"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def find_category_for_user(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {
                "_id": category_id,
                "is_deleted": False,
                "$or": [{"user_id": user_id}, {"user_id": None, "is_system": True}],
            }
        )

    async def find_account_for_user(
        self, *, user_id: ObjectId, account_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._accounts.find_one(
            {"_id": account_id, "user_id": user_id, "is_deleted": False}
        )

    async def lookup_categories_map(
        self, *, user_id: ObjectId, category_ids: list[ObjectId]
    ) -> dict[ObjectId, dict[str, Any]]:
        if not category_ids:
            return {}
        docs = await self._categories.find(
            {
                "_id": {"$in": category_ids},
                "$or": [{"user_id": user_id}, {"user_id": None, "is_system": True}],
            }
        ).to_list(length=len(category_ids) + 10)
        return {d["_id"]: d for d in docs}

    async def lookup_accounts_map(
        self, *, user_id: ObjectId, account_ids: list[ObjectId]
    ) -> dict[ObjectId, dict[str, Any]]:
        if not account_ids:
            return {}
        docs = await self._accounts.find({"_id": {"$in": account_ids}, "user_id": user_id}).to_list(
            length=len(account_ids) + 10
        )
        return {d["_id"]: d for d in docs}

    async def insert_rule(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = await self._rules.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def find_rule_by_id(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._rules.find_one(
            {"_id": recurring_id, "user_id": user_id, "is_deleted": False}
        )

    async def list_rules(
        self,
        *,
        user_id: ObjectId,
        tx_type: str | None = None,
        status_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if tx_type:
            query["type"] = tx_type
        if status_filter:
            query["status"] = status_filter
        return await self._rules.find(query).sort("next_occurrence", ASCENDING).to_list(length=500)

    async def update_rule(
        self,
        *,
        user_id: ObjectId,
        recurring_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self._rules.find_one_and_update(
            {"_id": recurring_id, "user_id": user_id, "is_deleted": False},
            {"$set": updates},
            return_document=True,
        )

    async def claim_due_rule(
        self, *, now_utc: datetime, lock_seconds: int = 120
    ) -> dict[str, Any] | None:
        """Atomically claim one due active rule so concurrent workers never overlap."""
        lock_until = now_utc + timedelta(seconds=lock_seconds)
        return await self._rules.find_one_and_update(
            {
                "is_deleted": False,
                "status": "active",
                "next_occurrence": {"$lte": now_utc},
                "$or": [
                    {"processing_lock_until": {"$exists": False}},
                    {"processing_lock_until": None},
                    {"processing_lock_until": {"$lt": now_utc}},
                ],
            },
            {"$set": {"processing_lock_until": lock_until}},
            sort=[("next_occurrence", ASCENDING)],
            return_document=True,
        )

    async def release_rule_claim(
        self,
        *,
        recurring_id: ObjectId,
        updates: dict[str, Any],
    ) -> None:
        await self._rules.update_one(
            {"_id": recurring_id},
            {"$set": {**updates, "processing_lock_until": None}},
        )

    async def upsert_occurrence_idempotent(
        self, doc: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]:
        try:
            result = await self._occurrences.insert_one(doc)
            doc["_id"] = result.inserted_id
            return doc, True
        except DuplicateKeyError:
            existing = await self._occurrences.find_one(
                {
                    "recurring_id": doc["recurring_id"],
                    "scheduled_for_utc": doc["scheduled_for_utc"],
                }
            )
            assert existing is not None
            return existing, False

    async def update_occurrence(
        self, *, occurrence_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        return await self._occurrences.find_one_and_update(
            {"_id": occurrence_id},
            {"$set": updates},
            return_document=True,
        )

    async def list_occurrences(
        self,
        *,
        user_id: ObjectId,
        recurring_id: ObjectId | None = None,
        status_filter: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"user_id": user_id}
        if recurring_id is not None:
            query["recurring_id"] = recurring_id
        if status_filter:
            query["status"] = status_filter
        return (
            await self._occurrences.find(query)
            .sort("scheduled_for_utc", DESCENDING)
            .to_list(length=limit)
        )

    async def insert_transaction_idempotent(self, tx_doc: dict[str, Any]) -> tuple[ObjectId, bool]:
        try:
            result = await self._transactions.insert_one(tx_doc)
            return result.inserted_id, True
        except DuplicateKeyError:
            existing = await self._transactions.find_one(
                {
                    "recurring_source_id": tx_doc["recurring_source_id"],
                    "scheduled_for_utc": tx_doc["scheduled_for_utc"],
                    "is_deleted": False,
                }
            )
            assert existing is not None
            return existing["_id"], False

    async def record_job_execution(self, job_doc: dict[str, Any]) -> None:
        await self._jobs.update_one(
            {
                "recurring_id": job_doc["recurring_id"],
                "scheduled_for_utc": job_doc["scheduled_for_utc"],
            },
            {
                "$set": {
                    "status": job_doc["status"],
                    "retry_count": job_doc["retry_count"],
                    "error_message": job_doc.get("error_message"),
                    "updated_at": job_doc["updated_at"],
                },
                "$setOnInsert": {
                    "user_id": job_doc["user_id"],
                    "created_at": job_doc["updated_at"],
                },
            },
            upsert=True,
        )

    async def create_notification_if_new(self, doc: dict[str, Any]) -> bool:
        try:
            await self._notifications.insert_one(doc)
            return True
        except DuplicateKeyError:
            return False
