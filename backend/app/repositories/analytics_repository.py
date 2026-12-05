from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase


class AnalyticsRepository:
    """User-scoped MongoDB aggregation repository for financial analytics and reports."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._transactions = database["transactions"]
        self._accounts = database["accounts"]
        self._categories = database["categories"]
        self._settings = database["user_settings"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC", "week_starts_on": "monday"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
            "week_starts_on": str(doc.get("week_starts_on", "monday")),
        }

    async def list_distinct_currencies(self, user_id: ObjectId) -> list[str]:
        vals = await self._transactions.distinct(
            "currency", {"user_id": user_id, "is_deleted": False, "status": "posted"}
        )
        return sorted({str(v).upper() for v in vals if v})

    async def aggregate_period_totals(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        category_id: ObjectId | None = None,
        account_id: ObjectId | None = None,
    ) -> dict[str, int]:
        match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
            "type": {"$in": ["income", "expense"]},
        }
        if category_id is not None:
            match["category_id"] = category_id
        if account_id is not None:
            match["account_id"] = account_id

        pipeline: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$group": {
                    "_id": None,
                    "income_minor": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$eq": ["$type", "income"]},
                                        {"$ne": ["$is_refund", True]},
                                    ]
                                },
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                    "gross_expense_minor": {
                        "$sum": {"$cond": [{"$eq": ["$type", "expense"]}, "$amount_minor", 0]}
                    },
                    "refund_minor": {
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
                    "tx_count": {"$sum": 1},
                }
            },
        ]
        rows = await (await self._transactions.aggregate(pipeline)).to_list(length=1)
        if not rows:
            return {
                "income_minor": 0,
                "expense_minor": 0,
                "tx_count": 0,
            }
        row = rows[0]
        return {
            "income_minor": int(row.get("income_minor", 0)),
            "expense_minor": max(
                0, int(row.get("gross_expense_minor", 0)) - int(row.get("refund_minor", 0))
            ),
            "tx_count": int(row.get("tx_count", 0)),
        }

    async def aggregate_time_series(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        tz_name: str,
        date_format: str,
        category_id: ObjectId | None = None,
        account_id: ObjectId | None = None,
    ) -> list[dict[str, Any]]:
        match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
            "type": {"$in": ["income", "expense"]},
        }
        if category_id is not None:
            match["category_id"] = category_id
        if account_id is not None:
            match["account_id"] = account_id

        pipeline: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": date_format,
                            "date": "$occurred_at",
                            "timezone": tz_name,
                        }
                    },
                    "income_minor": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$eq": ["$type", "income"]},
                                        {"$ne": ["$is_refund", True]},
                                    ]
                                },
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                    "gross_expense_minor": {
                        "$sum": {"$cond": [{"$eq": ["$type", "expense"]}, "$amount_minor", 0]}
                    },
                    "refund_minor": {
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
                    "tx_count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=1000)

    async def aggregate_by_category(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        kind: str,
        account_id: ObjectId | None = None,
    ) -> list[dict[str, Any]]:
        match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
        }
        if account_id is not None:
            match["account_id"] = account_id
        if kind == "income":
            match["type"] = "income"
            match["is_refund"] = {"$ne": True}
        else:
            match["$or"] = [{"type": "expense"}, {"type": "income", "is_refund": True}]

        pipeline: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$category_id",
                    "gross": {
                        "$sum": {
                            "$cond": [
                                {"$ne": ["$is_refund", True]},
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                    "refund": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$is_refund", True]},
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                    "tx_count": {"$sum": 1},
                }
            },
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=500)

    async def aggregate_by_account(
        self,
        *,
        user_id: ObjectId,
        start_utc: datetime,
        end_utc: datetime,
        currency: str | None = None,
    ) -> tuple[list[dict[str, Any]], dict[ObjectId, dict[str, int]]]:
        acct_query: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if currency:
            acct_query["currency"] = currency.upper()
        accounts = await self._accounts.find(acct_query).to_list(length=200)
        if not accounts:
            return [], {}

        acct_ids = [a["_id"] for a in accounts]
        tx_match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "account_id": {"$in": acct_ids},
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
        }
        pipeline: list[dict[str, Any]] = [
            {"$match": tx_match},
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
                    "tx_count": {"$sum": 1},
                }
            },
        ]
        rows = await (await self._transactions.aggregate(pipeline)).to_list(length=200)
        flows = {
            row["_id"]: {
                "credits": int(row.get("credits", 0)),
                "debits": int(row.get("debits", 0)),
                "tx_count": int(row.get("tx_count", 0)),
            }
            for row in rows
        }
        return accounts, flows

    async def aggregate_expense_payment_methods(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> list[dict[str, Any]]:
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "type": "expense",
                    "currency": currency,
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                }
            },
            {
                "$group": {
                    "_id": {"$ifNull": ["$payment_method", "unspecified"]},
                    "amount_minor": {"$sum": "$amount_minor"},
                    "tx_count": {"$sum": 1},
                }
            },
            {"$sort": {"amount_minor": -1}},
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=50)

    async def aggregate_expense_merchants(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "type": "expense",
                    "currency": currency,
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                    "merchant": {"$type": "string", "$ne": ""},
                }
            },
            {
                "$group": {
                    "_id": "$merchant",
                    "amount_minor": {"$sum": "$amount_minor"},
                    "tx_count": {"$sum": 1},
                }
            },
            {"$sort": {"amount_minor": -1}},
            {"$limit": limit},
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=limit)

    async def list_largest_expenses(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        return (
            await self._transactions.find(
                {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "type": "expense",
                    "currency": currency,
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                }
            )
            .sort("amount_minor", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )

    async def list_report_transactions(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        tx_types: list[str],
        category_id: ObjectId | None = None,
        account_id: ObjectId | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "type": {"$in": tx_types},
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
        }
        if category_id is not None:
            query["category_id"] = category_id
        if account_id is not None:
            query["account_id"] = account_id
        total = await self._transactions.count_documents(query)
        skip = (page - 1) * page_size
        docs = (
            await self._transactions.find(query)
            .sort([("occurred_at", DESCENDING), ("_id", DESCENDING)])
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        return docs, total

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
