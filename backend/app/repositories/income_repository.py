import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

DEFAULT_INCOME_CATEGORIES: list[tuple[str, str, str, str]] = [
    ("Salary", "Regular employment wages and paycheck", "briefcase", "#548466"),
    ("Freelance", "Client contracts and consulting income", "laptop", "#577A62"),
    ("Business", "Business revenue and distributions", "building-2", "#466850"),
    ("Investments", "Dividends, capital gains, and yields", "trending-up", "#718BA8"),
    ("Rental Income", "Property and asset rental payments", "home", "#6D8B74"),
    ("Interest", "Savings and deposit interest", "percent", "#7D9D9C"),
    ("Bonus", "Performance and annual bonuses", "award", "#C69A50"),
    ("Commission", "Sales and referral commissions", "badge-dollar-sign", "#8E9B90"),
    ("Gift", "Monetary gifts and family transfers", "gift", "#A4907C"),
    ("Refund", "Merchant refunds and reimbursements", "rotate-ccw", "#718BA8"),
    ("Other Income", "Miscellaneous incoming funds", "wallet", "#777970"),
]


class IncomeRepository:
    """User-scoped MongoDB repository for income transactions, categories, and recurring rules."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._tx = database["transactions"]
        self._categories = database["categories"]
        self._accounts = database["accounts"]
        self._recurring = database["recurring_transactions"]
        self._settings = database["user_settings"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def ensure_default_income_categories(self, user_id: ObjectId) -> None:
        count = await self._categories.count_documents(
            {"user_id": user_id, "type": "income", "is_deleted": False}
        )
        if count > 0:
            return
        now = datetime.now(UTC)
        docs = [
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
        await self._categories.insert_many(docs)

    async def ensure_default_account(self, user_id: ObjectId, currency: str) -> None:
        count = await self._accounts.count_documents(
            {"user_id": user_id, "is_deleted": False, "is_archived": False}
        )
        if count > 0:
            return
        now = datetime.now(UTC)
        await self._accounts.insert_one(
            {
                "user_id": user_id,
                "name": "Primary Account",
                "name_normalized": "primary account",
                "account_type": "checking",
                "currency": currency.upper(),
                "opening_balance_minor": 0,
                "include_in_net_worth": True,
                "color": "#577A62",
                "is_archived": False,
                "is_deleted": False,
                "deleted_at": None,
                "created_at": now,
                "updated_at": now,
            }
        )

    async def list_active_accounts(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._accounts.find(
                {"user_id": user_id, "is_deleted": False, "is_archived": False}
            )
            .sort("name", 1)
            .to_list(length=100)
        )

    async def find_account(
        self, *, user_id: ObjectId, account_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._accounts.find_one(
            {"_id": account_id, "user_id": user_id, "is_deleted": False, "is_archived": False}
        )

    async def list_income_categories(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._categories.find(
                {"user_id": user_id, "type": "income", "is_deleted": False}
            )
            .sort("name", 1)
            .to_list(length=200)
        )

    async def find_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {"_id": category_id, "user_id": user_id, "type": "income", "is_deleted": False}
        )

    async def find_income_category_by_name(
        self, *, user_id: ObjectId, name: str
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {
                "user_id": user_id,
                "type": "income",
                "name_normalized": name.strip().lower(),
                "is_deleted": False,
            }
        )

    async def create_income_category(
        self,
        *,
        user_id: ObjectId,
        name: str,
        description: str | None,
        icon: str,
        color: str,
        is_active: bool,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        doc: dict[str, Any] = {
            "user_id": user_id,
            "name": name.strip(),
            "name_normalized": name.strip().lower(),
            "description": description,
            "type": "income",
            "icon": icon,
            "color": color,
            "is_active": is_active,
            "is_system": False,
            "is_deleted": False,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
        res = await self._categories.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def update_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._categories.find_one_and_update(
            {"_id": category_id, "user_id": user_id, "type": "income", "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def category_in_use(self, *, user_id: ObjectId, category_id: ObjectId) -> bool:
        tx_count = await self._tx.count_documents(
            {"user_id": user_id, "category_id": category_id, "is_deleted": False}
        )
        if tx_count > 0:
            return True
        rec_count = await self._recurring.count_documents(
            {"user_id": user_id, "category_id": category_id, "is_deleted": False}
        )
        return rec_count > 0

    async def soft_delete_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> bool:
        now = datetime.now(UTC)
        res = await self._categories.update_one(
            {"_id": category_id, "user_id": user_id, "type": "income", "is_deleted": False},
            {"$set": {"is_deleted": True, "deleted_at": now, "updated_at": now}},
        )
        return res.modified_count > 0

    async def create_income(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._tx.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def find_income_by_id(
        self, *, user_id: ObjectId, income_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._tx.find_one(
            {"_id": income_id, "user_id": user_id, "type": "income", "is_deleted": False}
        )

    async def update_income(
        self, *, user_id: ObjectId, income_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._tx.find_one_and_update(
            {"_id": income_id, "user_id": user_id, "type": "income", "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def soft_delete_income(self, *, user_id: ObjectId, income_id: ObjectId) -> bool:
        now = datetime.now(UTC)
        res = await self._tx.update_one(
            {"_id": income_id, "user_id": user_id, "type": "income", "is_deleted": False},
            {
                "$set": {
                    "is_deleted": True,
                    "status": "reversed",
                    "deleted_at": now,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def list_income(
        self,
        *,
        user_id: ObjectId,
        q: str | None,
        category_id: ObjectId | None,
        account_id: ObjectId | None,
        start_utc: datetime | None,
        end_utc: datetime | None,
        min_amount_minor: int | None,
        max_amount_minor: int | None,
        sort_by: str,
        sort_order: int,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        filt: dict[str, Any] = {"user_id": user_id, "type": "income", "is_deleted": False}
        if q:
            escaped = re.escape(q.strip())
            filt["title"] = {"$regex": escaped, "$options": "i"}
        if category_id is not None:
            filt["category_id"] = category_id
        if account_id is not None:
            filt["account_id"] = account_id
        if start_utc is not None or end_utc is not None:
            date_filt: dict[str, Any] = {}
            if start_utc is not None:
                date_filt["$gte"] = start_utc
            if end_utc is not None:
                date_filt["$lt"] = end_utc
            filt["occurred_at"] = date_filt
        if min_amount_minor is not None or max_amount_minor is not None:
            amt_filt: dict[str, Any] = {}
            if min_amount_minor is not None:
                amt_filt["$gte"] = min_amount_minor
            if max_amount_minor is not None:
                amt_filt["$lte"] = max_amount_minor
            filt["amount_minor"] = amt_filt

        total = await self._tx.count_documents(filt)
        allowed = {"occurred_at", "amount_minor", "title"}
        sort_field = sort_by if sort_by in allowed else "occurred_at"
        skip = (page - 1) * page_size
        docs = (
            await self._tx.find(filt)
            .sort([(sort_field, sort_order), ("_id", sort_order)])
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        return docs, total

    async def list_all_posted_income_for_summary(
        self, *, user_id: ObjectId, currency: str
    ) -> list[dict[str, Any]]:
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "type": "income",
                    "status": "posted",
                    "is_deleted": False,
                    "currency": currency,
                }
            },
            {"$project": {"amount_minor": 1, "category_id": 1, "occurred_at": 1, "is_refund": 1}},
        ]
        return await (await self._tx.aggregate(pipeline)).to_list(length=50000)

    async def create_recurring_income(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._recurring.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def list_recurring_income(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._recurring.find(
                {"user_id": user_id, "type": "income", "is_deleted": False}
            )
            .sort("next_occurrence", 1)
            .to_list(length=200)
        )

    async def find_recurring_by_id(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._recurring.find_one(
            {"_id": recurring_id, "user_id": user_id, "type": "income", "is_deleted": False}
        )

    async def update_recurring_income(
        self, *, user_id: ObjectId, recurring_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._recurring.find_one_and_update(
            {"_id": recurring_id, "user_id": user_id, "type": "income", "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def soft_delete_recurring_income(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> bool:
        now = datetime.now(UTC)
        res = await self._recurring.update_one(
            {"_id": recurring_id, "user_id": user_id, "type": "income", "is_deleted": False},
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

    async def list_due_recurring_income(self, now_utc: datetime) -> list[dict[str, Any]]:
        return (
            await self._recurring.find(
                {
                    "type": "income",
                    "is_active": True,
                    "is_deleted": False,
                    "next_occurrence": {"$lte": now_utc},
                }
            )
            .sort("next_occurrence", 1)
            .to_list(length=200)
        )

    async def insert_recurring_occurrence_idempotent(self, tx_doc: dict[str, Any]) -> bool:
        existing = await self._tx.find_one(
            {
                "recurring_source_id": tx_doc["recurring_source_id"],
                "scheduled_for_utc": tx_doc["scheduled_for_utc"],
                "is_deleted": False,
            }
        )
        if existing is not None:
            return False
        try:
            await self._tx.insert_one(tx_doc)
            return True
        except DuplicateKeyError:
            return False

    async def advance_recurring_next_occurrence(
        self,
        *,
        recurring_id: ObjectId,
        expected_next_utc: datetime,
        new_next_utc: datetime | None,
        still_active: bool,
    ) -> bool:
        now = datetime.now(UTC)
        updates: dict[str, Any] = {
            "last_run_at": now,
            "is_active": still_active,
            "updated_at": now,
        }
        if new_next_utc is not None:
            updates["next_occurrence"] = new_next_utc
        res = await self._recurring.update_one(
            {"_id": recurring_id, "next_occurrence": expected_next_utc, "is_deleted": False},
            {"$set": updates},
        )
        return res.modified_count > 0

