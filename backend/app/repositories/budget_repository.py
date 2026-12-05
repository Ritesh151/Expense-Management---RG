from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError


def local_date_range_to_utc(
    start_date: date,
    end_date_inclusive: date,
    tz_name: str,
) -> tuple[datetime, datetime]:
    """Convert inclusive local [start_date, end_date] to half-open UTC [start, end)."""
    tz = ZoneInfo(tz_name)
    start_local = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=tz)
    end_next = end_date_inclusive + timedelta(days=1)
    end_local = datetime(end_next.year, end_next.month, end_next.day, 0, 0, 0, tzinfo=tz)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


class BudgetRepository:
    """User-scoped MongoDB repository for budgets, tracking aggregations, alerts, and settings."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._budgets = database["budgets"]
        self._alerts = database["budget_alerts"]
        self._settings = database["user_settings"]
        self._categories = database["categories"]
        self._accounts = database["accounts"]
        self._transactions = database["transactions"]

    async def get_user_settings(self, user_id: ObjectId) -> dict[str, Any]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {
                "default_budget_currency": "USD",
                "default_alert_thresholds": [50, 75, 90, 100],
                "budget_notifications_enabled": True,
                "default_rollover_policy": "none",
                "week_starts_on": "monday",
                "timezone": "UTC",
            }
        return {
            "default_budget_currency": str(
                doc.get("default_budget_currency", doc.get("default_currency", "USD"))
            ).upper(),
            "default_alert_thresholds": list(
                doc.get("default_alert_thresholds", [50, 75, 90, 100])
            ),
            "budget_notifications_enabled": bool(doc.get("budget_notifications_enabled", True)),
            "default_rollover_policy": str(doc.get("default_rollover_policy", "none")),
            "week_starts_on": str(doc.get("week_starts_on", "monday")),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def upsert_user_settings(
        self,
        *,
        user_id: ObjectId,
        updates: dict[str, Any],
        now_utc: datetime,
    ) -> dict[str, Any]:
        await self._settings.update_one(
            {"user_id": user_id},
            {
                "$set": {**updates, "updated_at": now_utc},
                "$setOnInsert": {"user_id": user_id, "created_at": now_utc},
            },
            upsert=True,
        )
        return await self.get_user_settings(user_id)

    async def find_categories_for_user(
        self,
        *,
        user_id: ObjectId,
        category_ids: list[ObjectId],
    ) -> list[dict[str, Any]]:
        if not category_ids:
            return []
        return await self._categories.find(
            {
                "_id": {"$in": category_ids},
                "is_deleted": False,
                "$or": [{"user_id": user_id}, {"user_id": None, "is_system": True}],
            }
        ).to_list(length=len(category_ids) + 5)

    async def find_accounts_for_user(
        self,
        *,
        user_id: ObjectId,
        account_ids: list[ObjectId],
    ) -> list[dict[str, Any]]:
        if not account_ids:
            return []
        return await self._accounts.find(
            {
                "_id": {"$in": account_ids},
                "user_id": user_id,
                "is_deleted": False,
            }
        ).to_list(length=len(account_ids) + 5)

    async def find_overlapping_budget(
        self,
        *,
        user_id: ObjectId,
        budget_type: str,
        currency: str,
        start_date_str: str,
        end_date_str: str,
        category_ids: list[ObjectId],
        exclude_budget_id: ObjectId | None = None,
    ) -> dict[str, Any] | None:
        query: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "active",
            "budget_type": budget_type,
            "currency": currency,
            "start_date": {"$lte": end_date_str},
            "end_date": {"$gte": start_date_str},
        }
        if exclude_budget_id is not None:
            query["_id"] = {"$ne": exclude_budget_id}

        candidates = await self._budgets.find(query).to_list(length=50)
        target_set = {str(cid) for cid in category_ids}
        for doc in candidates:
            doc_set = {str(cid) for cid in doc.get("category_ids", [])}
            if not target_set and not doc_set:
                return doc
            if target_set and doc_set and (target_set & doc_set):
                return doc
        return None

    async def insert_budget(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = await self._budgets.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def find_budget_by_id(
        self,
        *,
        user_id: ObjectId,
        budget_id: ObjectId,
    ) -> dict[str, Any] | None:
        return await self._budgets.find_one(
            {"_id": budget_id, "user_id": user_id, "is_deleted": False}
        )

    async def update_budget_fields(
        self,
        *,
        user_id: ObjectId,
        budget_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self._budgets.find_one_and_update(
            {"_id": budget_id, "user_id": user_id, "is_deleted": False},
            {"$set": updates},
            return_document=True,
        )

    async def soft_delete_budget(
        self,
        *,
        user_id: ObjectId,
        budget_id: ObjectId,
        now_utc: datetime,
    ) -> bool:
        result = await self._budgets.update_one(
            {"_id": budget_id, "user_id": user_id, "is_deleted": False},
            {"$set": {"is_deleted": True, "status": "archived", "updated_at": now_utc}},
        )
        return result.modified_count > 0

    async def list_budgets(
        self,
        *,
        user_id: ObjectId,
        status_filter: str | None = None,
        budget_type: str | None = None,
        currency: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if status_filter == "archived":
            query["status"] = "archived"
        elif status_filter in {"active", "upcoming", "completed"}:
            query["status"] = "active"
        if budget_type:
            query["budget_type"] = budget_type
        if currency:
            query["currency"] = currency.upper()
        if search:
            query["name"] = {"$regex": search, "$options": "i"}
        return await self._budgets.find(query).sort("start_date", DESCENDING).to_list(length=500)

    def _build_eligible_tx_match(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        category_ids: list[ObjectId],
        account_ids: list[ObjectId],
    ) -> dict[str, Any]:
        match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
            "exclude_from_budget": {"$ne": True},
            "excluded_from_reports": {"$ne": True},
            "$or": [
                {"type": "expense"},
                {"type": "income", "is_refund": True},
            ],
        }
        if category_ids:
            match["category_id"] = {"$in": category_ids}
        if account_ids:
            match["account_id"] = {"$in": account_ids}
        return match

    async def aggregate_budget_spending(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        category_ids: list[ObjectId],
        account_ids: list[ObjectId],
    ) -> tuple[int, dict[ObjectId | None, int]]:
        """
        Compute net eligible expenses (posted expenses minus posted refunds)
        grouped by category_id, without double-counting any transaction.
        """
        match = self._build_eligible_tx_match(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_ids=category_ids,
            account_ids=account_ids,
        )
        pipeline: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$category_id",
                    "gross_expense": {
                        "$sum": {"$cond": [{"$eq": ["$type", "expense"]}, "$amount_minor", 0]}
                    },
                    "refund": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$eq": ["$type", "income"]},
                                        {"$eq": ["$is_refund", True]},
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
        rows = await (await self._transactions.aggregate(pipeline)).to_list(length=500)
        by_cat: dict[ObjectId | None, int] = {}
        total_gross = 0
        total_refund = 0
        for row in rows:
            gross = int(row.get("gross_expense", 0))
            refund = int(row.get("refund", 0))
            total_gross += gross
            total_refund += refund
            by_cat[row["_id"]] = max(0, gross - refund)
        total_net = max(0, total_gross - total_refund)
        return total_net, by_cat

    async def list_eligible_transactions(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        category_ids: list[ObjectId],
        account_ids: list[ObjectId],
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        match = self._build_eligible_tx_match(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_ids=category_ids,
            account_ids=account_ids,
        )
        return (
            await self._transactions.find(match)
            .sort("occurred_at", DESCENDING)
            .to_list(length=limit)
        )

    async def lookup_categories_map(
        self,
        *,
        user_id: ObjectId,
        category_ids: list[ObjectId],
    ) -> dict[ObjectId, dict[str, Any]]:
        if not category_ids:
            return {}
        docs = await self._categories.find(
            {
                "_id": {"$in": category_ids},
                "$or": [{"user_id": user_id}, {"user_id": None, "is_system": True}],
            }
        ).to_list(length=len(category_ids) + 10)
        return {doc["_id"]: doc for doc in docs}

    async def lookup_accounts_map(
        self,
        *,
        user_id: ObjectId,
        account_ids: list[ObjectId],
    ) -> dict[ObjectId, dict[str, Any]]:
        if not account_ids:
            return {}
        docs = await self._accounts.find({"_id": {"$in": account_ids}, "user_id": user_id}).to_list(
            length=len(account_ids) + 10
        )
        return {doc["_id"]: doc for doc in docs}

    async def create_alert_if_new(self, alert_doc: dict[str, Any]) -> dict[str, Any] | None:
        try:
            result = await self._alerts.insert_one(alert_doc)
            alert_doc["_id"] = result.inserted_id
            return alert_doc
        except DuplicateKeyError:
            return None

    async def list_alerts(
        self,
        *,
        user_id: ObjectId,
        budget_id: ObjectId | None = None,
        unread_only: bool = False,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"user_id": user_id}
        if budget_id is not None:
            query["budget_id"] = budget_id
        if unread_only:
            query["is_read"] = False
        return await self._alerts.find(query).sort("created_at", DESCENDING).to_list(length=limit)

    async def mark_alert_read(
        self,
        *,
        user_id: ObjectId,
        alert_id: ObjectId,
    ) -> bool:
        result = await self._alerts.update_one(
            {"_id": alert_id, "user_id": user_id},
            {"$set": {"is_read": True}},
        )
        return result.modified_count > 0
