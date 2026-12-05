from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase


class DashboardRepository:
    """User-scoped MongoDB aggregation repository for dashboard analytics."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._settings = database["user_settings"]
        self._accounts = database["accounts"]
        self._categories = database["categories"]
        self._transactions = database["transactions"]
        self._budgets = database["budgets"]

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, Any]:
        doc = await self._settings.find_one({"user_id": user_id})
        if doc is None:
            return {
                "default_currency": "USD",
                "timezone": "UTC",
                "week_starts_on": "monday",
            }
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
            "week_starts_on": str(doc.get("week_starts_on", "monday")),
        }

    async def aggregate_net_balance_minor(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        as_of_utc: datetime | None = None,
    ) -> int:
        """
        Compute net balance = sum(opening_balance_minor) + posted credits - posted debits
        across active accounts matching currency and include_in_net_worth=True.
        """
        accounts = await self._accounts.find(
            {
                "user_id": user_id,
                "is_deleted": False,
                "is_archived": False,
                "include_in_net_worth": True,
                "currency": currency,
            }
        ).to_list(length=200)

        if not accounts:
            return 0

        account_ids = [acct["_id"] for acct in accounts]
        opening_total = sum(int(acct.get("opening_balance_minor", 0)) for acct in accounts)

        tx_match: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "status": "posted",
            "currency": currency,
            "account_id": {"$in": account_ids},
        }
        if as_of_utc is not None:
            tx_match["occurred_at"] = {"$lt": as_of_utc}

        pipeline: list[dict[str, Any]] = [
            {"$match": tx_match},
            {
                "$group": {
                    "_id": None,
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

        rows = await (await self._transactions.aggregate(pipeline)).to_list(length=1)
        if not rows:
            return opening_total

        credits = int(rows[0].get("credits", 0))
        debits = int(rows[0].get("debits", 0))
        return opening_total + credits - debits

    async def aggregate_period_totals(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> dict[str, int]:
        """Aggregate gross income, refunds, and gross expenses in MongoDB."""
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "currency": currency,
                    "type": {"$in": ["income", "expense"]},
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                }
            },
            {
                "$group": {
                    "_id": None,
                    "gross_income_minor": {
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
                    "gross_expense_minor": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$type", "expense"]},
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                }
            },
        ]

        rows = await (await self._transactions.aggregate(pipeline)).to_list(length=1)
        if not rows:
            return {
                "gross_income_minor": 0,
                "refund_minor": 0,
                "gross_expense_minor": 0,
            }
        return {
            "gross_income_minor": int(rows[0].get("gross_income_minor", 0)),
            "refund_minor": int(rows[0].get("refund_minor", 0)),
            "gross_expense_minor": int(rows[0].get("gross_expense_minor", 0)),
        }

    async def aggregate_cash_flow_series(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        timezone_name: str,
        date_format: str,
    ) -> list[dict[str, Any]]:
        """Aggregate income, expense, and refund buckets grouped by local date format."""
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "currency": currency,
                    "type": {"$in": ["income", "expense"]},
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                }
            },
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": date_format,
                            "date": "$occurred_at",
                            "timezone": timezone_name,
                        }
                    },
                    "gross_income_minor": {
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
                    "gross_expense_minor": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$type", "expense"]},
                                "$amount_minor",
                                0,
                            ]
                        }
                    },
                }
            },
            {"$sort": {"_id": 1}},
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=400)

    async def aggregate_category_breakdown(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> list[dict[str, Any]]:
        """Aggregate net category spending in MongoDB with category metadata lookup."""
        pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "currency": currency,
                    "occurred_at": {"$gte": start_utc, "$lt": end_utc},
                    "$or": [
                        {"type": "expense"},
                        {"type": "income", "is_refund": True},
                    ],
                }
            },
            {
                "$group": {
                    "_id": "$category_id",
                    "gross_expense_minor": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$type", "expense"]},
                                "$amount_minor",
                                0,
                            ]
                        }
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
                }
            },
            {
                "$lookup": {
                    "from": "categories",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "category",
                }
            },
            {"$sort": {"gross_expense_minor": -1}},
        ]
        return await (await self._transactions.aggregate(pipeline)).to_list(length=100)

    async def list_recent_transactions(
        self,
        *,
        user_id: ObjectId,
        currency: str | None,
        start_utc: datetime,
        end_utc: datetime,
        page: int,
        page_size: int,
        sort_order: int,
    ) -> tuple[list[dict[str, Any]], int]:
        """Fetch paginated user-scoped transactions with category and account names."""
        match_filter: dict[str, Any] = {
            "user_id": user_id,
            "is_deleted": False,
            "occurred_at": {"$gte": start_utc, "$lt": end_utc},
        }
        if currency:
            match_filter["currency"] = currency

        total_items = await self._transactions.count_documents(match_filter)
        skip = (page - 1) * page_size

        pipeline: list[dict[str, Any]] = [
            {"$match": match_filter},
            {"$sort": {"occurred_at": sort_order, "_id": sort_order}},
            {"$skip": skip},
            {"$limit": page_size},
            {
                "$lookup": {
                    "from": "categories",
                    "localField": "category_id",
                    "foreignField": "_id",
                    "as": "category_doc",
                }
            },
            {
                "$lookup": {
                    "from": "accounts",
                    "localField": "account_id",
                    "foreignField": "_id",
                    "as": "account_doc",
                }
            },
        ]
        items = await (await self._transactions.aggregate(pipeline)).to_list(length=page_size)
        return items, total_items

    async def get_budget_overview_rows(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        target_month: str,
        month_start_utc: datetime,
        month_end_utc: datetime,
    ) -> tuple[list[dict[str, Any]], dict[ObjectId | None, int], dict[ObjectId, str]]:
        """Fetch user budgets for target_month and aggregate month spending by category."""
        budgets = await self._budgets.find(
            {
                "user_id": user_id,
                "is_deleted": False,
                "month": target_month,
                "currency": currency,
            }
        ).to_list(length=100)

        if not budgets:
            return [], {}, {}

        category_ids = [b["category_id"] for b in budgets if b.get("category_id") is not None]
        cat_names: dict[ObjectId, str] = {}
        if category_ids:
            cats = await self._categories.find(
                {"_id": {"$in": category_ids}, "user_id": user_id}
            ).to_list(length=100)
            for cat in cats:
                cat_names[cat["_id"]] = str(cat.get("name", "Category"))

        spending_pipeline: list[dict[str, Any]] = [
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                    "status": "posted",
                    "currency": currency,
                    "occurred_at": {"$gte": month_start_utc, "$lt": month_end_utc},
                    "$or": [
                        {"type": "expense"},
                        {"type": "income", "is_refund": True},
                    ],
                }
            },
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
        spent_rows = await (await self._transactions.aggregate(spending_pipeline)).to_list(
            length=200
        )
        spent_by_cat: dict[ObjectId | None, int] = {}
        total_spent_all = 0
        for row in spent_rows:
            net = max(0, int(row.get("gross_expense", 0)) - int(row.get("refund", 0)))
            spent_by_cat[row["_id"]] = net
            total_spent_all += net
        spent_by_cat[None] = total_spent_all

        return budgets, spent_by_cat, cat_names
