import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase


class AccountRepository:
    """User-scoped MongoDB repository for accounts, balances, transfers, and account ledger."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._accounts = database["accounts"]
        self._tx = database["transactions"]
        self._transfers = database["transfers"]
        self._categories = database["categories"]
        self._settings = database["user_settings"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def list_accounts(
        self, *, user_id: ObjectId, include_archived: bool = False
    ) -> list[dict[str, Any]]:
        filt: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if not include_archived:
            filt["is_archived"] = False
        return await self._accounts.find(filt).sort("name", 1).to_list(length=200)

    async def find_account_by_id(
        self, *, user_id: ObjectId, account_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._accounts.find_one(
            {"_id": account_id, "user_id": user_id, "is_deleted": False}
        )

    async def find_account_by_name(self, *, user_id: ObjectId, name: str) -> dict[str, Any] | None:
        return await self._accounts.find_one(
            {
                "user_id": user_id,
                "name_normalized": name.strip().lower(),
                "is_deleted": False,
            }
        )

    async def clear_default_account(self, user_id: ObjectId) -> None:
        await self._accounts.update_many(
            {"user_id": user_id, "is_default": True, "is_deleted": False},
            {"$set": {"is_default": False, "updated_at": datetime.now(UTC)}},
        )

    async def create_account(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._accounts.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def update_account(
        self, *, user_id: ObjectId, account_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._accounts.find_one_and_update(
            {"_id": account_id, "user_id": user_id, "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def account_has_transactions(self, *, user_id: ObjectId, account_id: ObjectId) -> bool:
        count = await self._tx.count_documents({"user_id": user_id, "account_id": account_id})
        return count > 0

    async def soft_delete_account(self, *, user_id: ObjectId, account_id: ObjectId) -> bool:
        now = datetime.now(UTC)
        res = await self._accounts.update_one(
            {"_id": account_id, "user_id": user_id, "is_deleted": False},
            {
                "$set": {
                    "is_deleted": True,
                    "is_archived": True,
                    "deleted_at": now,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def aggregate_account_flows(self, user_id: ObjectId) -> dict[ObjectId, tuple[int, int]]:
        """
        Return {account_id: (credits_minor, debits_minor)} across all posted,
        non-deleted transactions for the user.
        """
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                }
            },
            {
                "$group": {
                    "_id": "$account_id",
                    "credits": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$or": [
                                        {"$eq": ["$type", "income"]},
                                        {
                                            "$and": [
                                                {"$eq": ["$type", "transfer"]},
                                                {"$eq": ["$transfer_direction", "in"]},
                                            ]
                                        },
                                    ]
                                },
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                    "debits": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$or": [
                                        {"$eq": ["$type", "expense"]},
                                        {
                                            "$and": [
                                                {"$eq": ["$type", "transfer"]},
                                                {"$eq": ["$transfer_direction", "out"]},
                                            ]
                                        },
                                    ]
                                },
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                }
            },
        ]
        rows = await (await self._tx.aggregate(pipeline)).to_list(length=500)
        return {
            row["_id"]: (int(row.get("credits", 0)), int(row.get("debits", 0)))
            for row in rows
            if row.get("_id") is not None
        }

    async def find_transfer_by_idempotency_key(
        self, *, user_id: ObjectId, idempotency_key: str
    ) -> dict[str, Any] | None:
        return await self._transfers.find_one(
            {"user_id": user_id, "idempotency_key": idempotency_key}
        )

    async def create_transfer_and_legs(
        self,
        *,
        transfer_doc: dict[str, Any],
        debit_leg: dict[str, Any],
        credit_leg: dict[str, Any],
    ) -> dict[str, Any]:
        res = await self._transfers.insert_one(transfer_doc)
        transfer_doc["_id"] = res.inserted_id
        debit_leg["transfer_group_id"] = res.inserted_id
        credit_leg["transfer_group_id"] = res.inserted_id
        await self._tx.insert_many([debit_leg, credit_leg])
        return transfer_doc

    async def list_transfers(self, user_id: ObjectId, limit: int = 50) -> list[dict[str, Any]]:
        return (
            await self._transfers.find({"user_id": user_id})
            .sort("occurred_at", -1)
            .to_list(length=limit)
        )

    async def find_transfer_by_id(
        self, *, user_id: ObjectId, transfer_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._transfers.find_one({"_id": transfer_id, "user_id": user_id})

    async def reverse_transfer_and_legs(
        self, *, user_id: ObjectId, transfer_id: ObjectId
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        updated = await self._transfers.find_one_and_update(
            {"_id": transfer_id, "user_id": user_id, "status": "posted"},
            {"$set": {"status": "reversed", "reversed_at": now, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            return None
        await self._tx.update_many(
            {"user_id": user_id, "transfer_group_id": transfer_id},
            {
                "$set": {
                    "status": "reversed",
                    "is_deleted": True,
                    "deleted_at": now,
                    "updated_at": now,
                }
            },
        )
        return updated

    async def list_account_transactions(
        self,
        *,
        user_id: ObjectId,
        account_id: ObjectId,
        q: str | None,
        tx_type: str | None,
        start_utc: datetime | None,
        end_utc: datetime | None,
        sort_order: int,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int, dict[ObjectId, str]]:
        filt: dict[str, Any] = {
            "user_id": user_id,
            "account_id": account_id,
            "is_deleted": False,
        }
        if q:
            escaped = re.escape(q.strip())
            filt["title"] = {"$regex": escaped, "$options": "i"}
        if tx_type:
            filt["type"] = tx_type
        if start_utc is not None or end_utc is not None:
            df: dict[str, Any] = {}
            if start_utc is not None:
                df["$gte"] = start_utc
            if end_utc is not None:
                df["$lt"] = end_utc
            filt["occurred_at"] = df

        total = await self._tx.count_documents(filt)
        skip = (page - 1) * page_size
        docs = (
            await self._tx.find(filt)
            .sort([("occurred_at", sort_order), ("_id", sort_order)])
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        cat_ids = list({d["category_id"] for d in docs if d.get("category_id") is not None})
        cat_names: dict[ObjectId, str] = {}
        if cat_ids:
            cats = await self._categories.find(
                {"_id": {"$in": cat_ids}, "user_id": user_id}
            ).to_list(length=200)
            cat_names = {c["_id"]: str(c["name"]) for c in cats}
        return docs, total, cat_names
