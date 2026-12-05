import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

DEFAULT_EXPENSE_CATEGORIES: list[tuple[str, str, str, str]] = [
    # Essential (8)
    ("Groceries", "Supermarket and household food", "shopping-cart", "#577A62"),
    ("Rent", "Monthly housing rent or lease", "home", "#718BA8"),
    ("Electricity", "Electric utility bills", "zap", "#C69A50"),
    ("Water", "Water and sanitation utility", "droplets", "#718BA8"),
    ("Internet", "Home fiber and mobile data", "wifi", "#7D9D9C"),
    ("Gas", "Fuel and natural gas", "flame", "#B96B65"),
    ("Healthcare", "Medical, pharmacy, and clinics", "heart-pulse", "#B96B65"),
    ("Education", "Tuition, courses, and books", "graduation-cap", "#577A62"),
    # Lifestyle (7)
    ("Shopping", "Retail, apparel, and electronics", "shopping-bag", "#8E9B90"),
    ("Restaurants", "Dining out, cafes, and delivery", "utensils", "#C69A50"),
    ("Entertainment", "Movies, concerts, and leisure", "film", "#718BA8"),
    ("Travel", "Flights, hotels, and trips", "plane", "#6D8B74"),
    ("Transportation", "Transit, rideshare, and parking", "car", "#777970"),
    ("Personal Care", "Grooming, wellness, and salon", "sparkles", "#A4907C"),
    ("Fitness", "Gym memberships and sports", "dumbbell", "#548466"),
    # Financial (5)
    ("Loan Payments", "Principal and loan installments", "landmark", "#B96B65"),
    ("Insurance", "Health, auto, and life premiums", "shield", "#718BA8"),
    ("Bank Charges", "Account and wire fees", "credit-card", "#777970"),
    ("Taxes", "Income, property, and local taxes", "file-text", "#B96B65"),
    ("Subscriptions", "Software and recurring memberships", "repeat", "#C69A50"),
    # Other (5)
    ("Gifts", "Presents and celebrations", "gift", "#A4907C"),
    ("Donations", "Charitable giving and causes", "heart-handshake", "#548466"),
    ("Pets", "Pet food, vet, and supplies", "paw-print", "#8E9B90"),
    ("Home Maintenance", "Repairs and home upkeep", "wrench", "#777970"),
    ("Other Expenses", "Miscellaneous outgoing expenses", "receipt", "#777970"),
]


class ExpenseRepository:
    """User-scoped MongoDB repository for expense transactions, categories, and recurring rules."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._tx = database["transactions"]
        self._categories = database["categories"]
        self._accounts = database["accounts"]
        self._recurring = database["recurring_transactions"]
        self._occurrences = database["recurring_occurrences"]
        self._settings = database["user_settings"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def ensure_default_expense_categories(self, user_id: ObjectId) -> None:
        count = await self._categories.count_documents(
            {"user_id": user_id, "type": "expense", "is_deleted": False}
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

    async def list_expense_categories(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._categories.find(
                {"user_id": user_id, "type": "expense", "is_deleted": False}
            )
            .sort("name", 1)
            .to_list(length=200)
        )

    async def find_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {"_id": category_id, "user_id": user_id, "type": "expense", "is_deleted": False}
        )

    async def find_expense_category_by_name(
        self, *, user_id: ObjectId, name: str
    ) -> dict[str, Any] | None:
        return await self._categories.find_one(
            {
                "user_id": user_id,
                "type": "expense",
                "name_normalized": name.strip().lower(),
                "is_deleted": False,
            }
        )

    async def create_expense_category(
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
            "type": "expense",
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

    async def update_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._categories.find_one_and_update(
            {"_id": category_id, "user_id": user_id, "type": "expense", "is_deleted": False},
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

    async def soft_delete_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> bool:
        now = datetime.now(UTC)
        res = await self._categories.update_one(
            {"_id": category_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {"$set": {"is_deleted": True, "deleted_at": now, "updated_at": now}},
        )
        return res.modified_count > 0

    async def create_expense(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._tx.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def find_expense_by_id(
        self, *, user_id: ObjectId, expense_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._tx.find_one(
            {"_id": expense_id, "user_id": user_id, "type": "expense", "is_deleted": False}
        )

    async def update_expense(
        self, *, user_id: ObjectId, expense_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._tx.find_one_and_update(
            {"_id": expense_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def soft_delete_expense(self, *, user_id: ObjectId, expense_id: ObjectId) -> bool:
        now = datetime.now(UTC)
        res = await self._tx.update_one(
            {"_id": expense_id, "user_id": user_id, "type": "expense", "is_deleted": False},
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

    async def add_attachment_metadata(
        self,
        *,
        user_id: ObjectId,
        expense_id: ObjectId,
        attachment_doc: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self._tx.find_one_and_update(
            {"_id": expense_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {
                "$push": {"attachments": attachment_doc},
                "$set": {"updated_at": datetime.now(UTC)},
            },
            return_document=ReturnDocument.AFTER,
        )

    async def remove_attachment_metadata(
        self,
        *,
        user_id: ObjectId,
        expense_id: ObjectId,
        attachment_id: str,
    ) -> dict[str, Any] | None:
        return await self._tx.find_one_and_update(
            {"_id": expense_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {
                "$pull": {"attachments": {"attachment_id": attachment_id}},
                "$set": {"updated_at": datetime.now(UTC)},
            },
            return_document=ReturnDocument.AFTER,
        )

    async def list_expenses(
        self,
        *,
        user_id: ObjectId,
        q: str | None,
        category_id: ObjectId | None,
        account_id: ObjectId | None,
        payment_method: str | None,
        tag: str | None,
        start_utc: datetime | None,
        end_utc: datetime | None,
        min_amount_minor: int | None,
        max_amount_minor: int | None,
        sort_by: str,
        sort_order: int,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        filt: dict[str, Any] = {
            "user_id": user_id,
            "type": "expense",
            "is_deleted": False,
        }
        if q:
            escaped = re.escape(q.strip())
            filt["$or"] = [
                {"title": {"$regex": escaped, "$options": "i"}},
                {"merchant": {"$regex": escaped, "$options": "i"}},
            ]
        if category_id is not None:
            filt["category_id"] = category_id
        if account_id is not None:
            filt["account_id"] = account_id
        if payment_method:
            filt["payment_method"] = payment_method
        if tag:
            filt["tags"] = tag.strip().lower()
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
        allowed_sorts = {"occurred_at", "amount_minor", "title", "merchant"}
        sort_field = sort_by if sort_by in allowed_sorts else "occurred_at"
        skip = (page - 1) * page_size
        docs = (
            await self._tx.find(filt)
            .sort([(sort_field, sort_order), ("_id", sort_order)])
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        return docs, total

    async def list_posted_expenses_and_refunds(
        self, *, user_id: ObjectId, currency: str
    ) -> list[dict[str, Any]]:
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "status": "posted",
                    "is_deleted": False,
                    "currency": currency,
                    "$or": [
                        {"type": "expense"},
                        {"type": "income", "is_refund": True},
                    ],
                }
            },
            {
                "$project": {
                    "type": 1,
                    "is_refund": 1,
                    "amount_minor": 1,
                    "category_id": 1,
                    "account_id": 1,
                    "payment_method": 1,
                    "occurred_at": 1,
                }
            },
        ]
        return await (await self._tx.aggregate(pipeline)).to_list(length=50000)

    async def create_recurring_expense(self, doc: dict[str, Any]) -> dict[str, Any]:
        res = await self._recurring.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def list_recurring_expenses(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._recurring.find({"user_id": user_id, "type": "expense", "is_deleted": False})
            .sort("next_occurrence", 1)
            .to_list(length=200)
        )

    async def find_recurring_by_id(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._recurring.find_one(
            {"_id": recurring_id, "user_id": user_id, "type": "expense", "is_deleted": False}
        )

    async def update_recurring_expense(
        self, *, user_id: ObjectId, recurring_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(UTC)
        return await self._recurring.find_one_and_update(
            {"_id": recurring_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def soft_delete_recurring_expense(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> bool:
        now = datetime.now(UTC)
        res = await self._recurring.update_one(
            {"_id": recurring_id, "user_id": user_id, "type": "expense", "is_deleted": False},
            {
                "$set": {
                    "is_deleted": True,
                    "status": "cancelled",
                    "is_active": False,
                    "deleted_at": now,
                    "updated_at": now,
                }
            },
        )
        return res.modified_count > 0

    async def list_due_recurring_expenses(self, now_utc: datetime) -> list[dict[str, Any]]:
        return (
            await self._recurring.find(
                {
                    "type": "expense",
                    "status": "active",
                    "is_deleted": False,
                    "next_occurrence": {"$lte": now_utc},
                }
            )
            .sort("next_occurrence", 1)
            .to_list(length=200)
        )

    async def list_occurrences_for_user(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._occurrences.find(
                {"user_id": user_id, "status": {"$in": ["due", "scheduled"]}}
            )
            .sort("scheduled_for_utc", 1)
            .to_list(length=200)
        )

    async def upsert_occurrence_idempotent(self, doc: dict[str, Any]) -> dict[str, Any] | None:
        existing = await self._occurrences.find_one(
            {
                "recurring_id": doc["recurring_id"],
                "scheduled_for_utc": doc["scheduled_for_utc"],
            }
        )
        if existing is not None:
            return None
        try:
            res = await self._occurrences.insert_one(doc)
            doc["_id"] = res.inserted_id
            return doc
        except DuplicateKeyError:
            return None

    async def find_occurrence(
        self, *, user_id: ObjectId, recurring_id: ObjectId, occurrence_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._occurrences.find_one(
            {"_id": occurrence_id, "user_id": user_id, "recurring_id": recurring_id}
        )

    async def mark_occurrence_status(
        self,
        *,
        occurrence_id: ObjectId,
        expected_statuses: list[str],
        new_status: str,
        transaction_id: ObjectId | None = None,
    ) -> dict[str, Any] | None:
        updates: dict[str, Any] = {"status": new_status, "updated_at": datetime.now(UTC)}
        if transaction_id is not None:
            updates["transaction_id"] = transaction_id
        return await self._occurrences.find_one_and_update(
            {"_id": occurrence_id, "status": {"$in": expected_statuses}},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def insert_recurring_tx_idempotent(self, tx_doc: dict[str, Any]) -> ObjectId | None:
        existing = await self._tx.find_one(
            {
                "recurring_source_id": tx_doc["recurring_source_id"],
                "scheduled_for_utc": tx_doc["scheduled_for_utc"],
                "is_deleted": False,
            }
        )
        if existing is not None:
            return None
        try:
            res = await self._tx.insert_one(tx_doc)
            return ObjectId(res.inserted_id)
        except DuplicateKeyError:
            return None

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
            "status": "active" if still_active else "paused",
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
