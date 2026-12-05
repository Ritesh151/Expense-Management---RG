from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.repositories.expense_repository import DEFAULT_EXPENSE_CATEGORIES
from app.repositories.income_repository import DEFAULT_INCOME_CATEGORIES


class CategoryRepository:
    """User-scoped MongoDB repository for unified income and expense category management."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._categories = database["categories"]
        self._tx = database["transactions"]
        self._recurring = database["recurring_transactions"]

    async def ensure_defaults(self, user_id: ObjectId) -> None:
        inc_count = await self._categories.count_documents(
            {"user_id": user_id, "type": "income", "is_deleted": False}
        )
        now = datetime.now(UTC)
        if inc_count == 0:
            await self._categories.insert_many(
                [
                    {
                        "user_id": user_id,
                        "name": name,
                        "name_normalized": name.lower(),
                        "description": desc,
                        "type": "income",
                        "icon": icon,
                        "color": color,
                        "is_active": True,
                        "is_system": True,
                        "is_deleted": False,
                        "deleted_at": None,
                        "created_at": now,
                        "updated_at": now,
                    }
                    for name, desc, icon, color in DEFAULT_INCOME_CATEGORIES
                ]
            )

        exp_count = await self._categories.count_documents(
            {"user_id": user_id, "type": "expense", "is_deleted": False}
        )
        if exp_count == 0:
            await self._categories.insert_many(
                [
                    {
                        "user_id": user_id,
                        "name": name,
                        "name_normalized": name.lower(),
                        "description": desc,
                        "type": "expense",
                        "icon": icon,
                        "color": color,
                        "is_active": True,
                        "is_system": True,
                        "is_deleted": False,
                        "deleted_at": None,
                        "created_at": now,
                        "updated_at": now,
                    }
                    for name, desc, icon, color in DEFAULT_EXPENSE_CATEGORIES
                ]
            )

    async def list_categories(
        self,
        *,
        user_id: ObjectId,
        cat_type: str | None = None,
        include_archived: bool = True,
    ) -> list[dict[str, Any]]:
        filt: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if cat_type:
            filt["type"] = cat_type
        if not include_archived:
            filt["is_active"] = True
        return (
            await self._categories.find(filt).sort([("type", 1), ("name", 1)]).to_list(length=500)
        )

    async def find_category_by_id(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {"_id": category_id, "user_id": user_id, "is_deleted": False}
        )

    async def find_category_by_name(
        self, *, user_id: ObjectId, cat_type: str, name: str
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {
                "user_id": user_id,
                "type": cat_type,
                "name_normalized": name.strip().lower(),
                "is_deleted": False,
            }
        )

    async def create_category(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._categories.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def update_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._categories.find_one_and_update(
            {"_id": category_id, "user_id": user_id, "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def count_transactions_by_category(self, user_id: ObjectId) -> dict[ObjectId, int]:
        pipeline: list[dict[str, Any]] = [
            {"$match": {"user_id": user_id, "is_deleted": False, "category_id": {"$ne": None}}},
            {"$group": {"_id": "$category_id", "count": {"$sum": 1}}},
        ]
        rows = await (await self._tx.aggregate(pipeline)).to_list(length=500)
        return {row["_id"]: int(row["count"]) for row in rows}

    async def reassign_category_transactions(
        self,
        *,
        user_id: ObjectId,
        from_category_id: ObjectId,
        to_category_id: ObjectId,
    ) -> int:
        now = datetime.now(UTC)
        res = await self._tx.update_many(
            {"user_id": user_id, "category_id": from_category_id},
            {"$set": {"category_id": to_category_id, "updated_at": now}},
        )
        await self._recurring.update_many(
            {"user_id": user_id, "category_id": from_category_id},
            {"$set": {"category_id": to_category_id, "updated_at": now}},
        )
        return res.modified_count

    async def soft_delete_category(self, *, user_id: ObjectId, category_id: ObjectId) -> bool:
        now = datetime.now(UTC)
        res = await self._categories.update_one(
            {"_id": category_id, "user_id": user_id, "is_deleted": False},
            {
                "$set": {
                    "is_deleted": True,
                    "is_active": False,
                    "deleted_at": now,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def list_category_transactions(
        self,
        *,
        user_id: ObjectId,
        category_id: ObjectId,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        filt: dict[str, Any] = {
            "user_id": user_id,
            "category_id": category_id,
            "is_deleted": False,
        }
        total = await self._tx.count_documents(filt)
        skip = (page - 1) * page_size
        docs = (
            await self._tx.find(filt)
            .sort([("occurred_at", -1), ("_id", -1)])
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        return docs, total
