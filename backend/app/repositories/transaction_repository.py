import re
from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase


class TransactionRepository:
    """User-scoped MongoDB repository for unified transactions, saved filters, and audit logs."""

    def __init__(self, database: AsyncDatabase[dict[str, Any]]) -> None:
        self._db = database
        self._transactions = database["transactions"]
        self._categories = database["categories"]
        self._accounts = database["accounts"]
        self._transfers = database["transfers"]
        self._saved_filters = database["saved_filters"]
        self._audit_logs = database["audit_logs"]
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

    async def find_matching_category_ids_by_name(
        self, *, user_id: ObjectId, escaped_regex: str
    ) -> list[ObjectId]:
        docs = await self._categories.find(
            {
                "is_deleted": False,
                "$or": [{"user_id": user_id}, {"user_id": None, "is_system": True}],
                "name": {"$regex": escaped_regex, "$options": "i"},
            },
            {"_id": 1},
        ).to_list(length=100)
        return [d["_id"] for d in docs]

    async def find_matching_account_ids_by_name(
        self, *, user_id: ObjectId, escaped_regex: str
    ) -> list[ObjectId]:
        docs = await self._accounts.find(
            {
                "user_id": user_id,
                "is_deleted": False,
                "name": {"$regex": escaped_regex, "$options": "i"},
            },
            {"_id": 1},
        ).to_list(length=100)
        return [d["_id"] for d in docs]

    def build_filter_query(
        self,
        *,
        user_id: ObjectId,
        start_utc: datetime | None = None,
        end_utc: datetime | None = None,
        kind: str = "all",
        category_id: ObjectId | None = None,
        account_id: ObjectId | None = None,
        payment_method: str | None = None,
        tx_status: str | None = None,
        currency: str | None = None,
        merchant: str | None = None,
        tag: str | None = None,
        min_amount_minor: int | None = None,
        max_amount_minor: int | None = None,
        exact_amount_minor: int | None = None,
        include_archived: bool = False,
        search_q: str | None = None,
        search_cat_ids: list[ObjectId] | None = None,
        search_acct_ids: list[ObjectId] | None = None,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        and_clauses: list[dict[str, Any]] = []

        if not include_archived:
            query["is_archived"] = {"$ne": True}

        if start_utc is not None or end_utc is not None:
            dt_filter: dict[str, Any] = {}
            if start_utc is not None:
                dt_filter["$gte"] = start_utc
            if end_utc is not None:
                dt_filter["$lt"] = end_utc
            query["occurred_at"] = dt_filter

        if kind == "income":
            query["type"] = "income"
            query["is_refund"] = {"$ne": True}
        elif kind == "expense":
            query["type"] = "expense"
        elif kind == "transfer":
            query["type"] = "transfer"
        elif kind == "refund":
            query["is_refund"] = True
        elif kind == "reversal":
            and_clauses.append({"$or": [{"status": "reversed"}, {"is_reversal": True}]})
        elif kind == "adjustment":
            query["is_adjustment"] = True

        if category_id is not None:
            query["category_id"] = category_id
        if account_id is not None:
            query["account_id"] = account_id
        if payment_method:
            query["payment_method"] = payment_method
        if tx_status:
            query["status"] = tx_status
        if currency:
            query["currency"] = currency.upper()
        if merchant:
            query["merchant"] = {"$regex": re.escape(merchant), "$options": "i"}
        if tag:
            query["tags"] = {"$regex": f"^{re.escape(tag)}$", "$options": "i"}

        if exact_amount_minor is not None:
            query["amount_minor"] = exact_amount_minor
        elif min_amount_minor is not None or max_amount_minor is not None:
            amt_filter: dict[str, int] = {}
            if min_amount_minor is not None:
                amt_filter["$gte"] = min_amount_minor
            if max_amount_minor is not None:
                amt_filter["$lte"] = max_amount_minor
            query["amount_minor"] = amt_filter

        if search_q:
            escaped = re.escape(search_q)
            or_terms: list[dict[str, Any]] = [
                {"title": {"$regex": escaped, "$options": "i"}},
                {"description": {"$regex": escaped, "$options": "i"}},
                {"merchant": {"$regex": escaped, "$options": "i"}},
                {"reference_number": {"$regex": escaped, "$options": "i"}},
                {"tags": {"$regex": escaped, "$options": "i"}},
            ]
            if ObjectId.is_valid(search_q):
                or_terms.append({"_id": ObjectId(search_q)})
            if search_cat_ids:
                or_terms.append({"category_id": {"$in": search_cat_ids}})
            if search_acct_ids:
                or_terms.append({"account_id": {"$in": search_acct_ids}})
            and_clauses.append({"$or": or_terms})

        if and_clauses:
            query["$and"] = and_clauses

        return query

    def _sort_spec(self, sort_key: str) -> list[tuple[str, int]]:
        mapping: dict[str, list[tuple[str, int]]] = {
            "newest": [("occurred_at", DESCENDING), ("_id", DESCENDING)],
            "oldest": [("occurred_at", ASCENDING), ("_id", ASCENDING)],
            "highest_amount": [("amount_minor", DESCENDING), ("_id", DESCENDING)],
            "lowest_amount": [("amount_minor", ASCENDING), ("_id", ASCENDING)],
            "title_asc": [("title", ASCENDING), ("_id", ASCENDING)],
            "recently_updated": [("updated_at", DESCENDING), ("_id", DESCENDING)],
        }
        return mapping.get(sort_key, [("occurred_at", DESCENDING), ("_id", DESCENDING)])

    async def list_transactions(
        self,
        *,
        query: dict[str, Any],
        sort_key: str,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        total_items = await self._transactions.count_documents(query)
        skip = (page - 1) * page_size
        docs = (
            await self._transactions.find(query)
            .sort(self._sort_spec(sort_key))
            .skip(skip)
            .limit(page_size)
            .to_list(length=page_size)
        )
        return docs, total_items

    async def list_all_matching_for_summary(
        self, *, query: dict[str, Any], limit: int = 5000
    ) -> list[dict[str, Any]]:
        return await self._transactions.find(
            query,
            {
                "_id": 1,
                "type": 1,
                "status": 1,
                "is_refund": 1,
                "amount_minor": 1,
                "currency": 1,
                "transfer_direction": 1,
            },
        ).to_list(length=limit)

    async def find_transaction_by_id(
        self, *, user_id: ObjectId, transaction_id: ObjectId
    ) -> dict[str, Any] | None:
        return await self._transactions.find_one(
            {"_id": transaction_id, "user_id": user_id, "is_deleted": False}
        )

    async def find_transactions_by_ids(
        self, *, user_id: ObjectId, transaction_ids: list[ObjectId]
    ) -> list[dict[str, Any]]:
        if not transaction_ids:
            return []
        return await self._transactions.find(
            {"_id": {"$in": transaction_ids}, "user_id": user_id, "is_deleted": False}
        ).to_list(length=len(transaction_ids))

    async def find_transfer_pair_account(
        self,
        *,
        user_id: ObjectId,
        transfer_group_id: ObjectId,
        exclude_tx_id: ObjectId,
    ) -> dict[str, Any] | None:
        return await self._transactions.find_one(
            {
                "user_id": user_id,
                "transfer_group_id": transfer_group_id,
                "_id": {"$ne": exclude_tx_id},
                "is_deleted": False,
            }
        )

    async def update_transaction(
        self,
        *,
        user_id: ObjectId,
        transaction_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self._transactions.find_one_and_update(
            {"_id": transaction_id, "user_id": user_id, "is_deleted": False},
            {"$set": updates},
            return_document=True,
        )

    async def insert_transaction(self, doc: dict[str, Any]) -> dict[str, Any]:
        result = await self._transactions.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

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

    async def record_audit_log(
        self,
        *,
        user_id: ObjectId,
        resource_id: ObjectId,
        action: str,
        summary: str,
        changes: dict[str, Any],
        now_utc: datetime,
    ) -> None:
        await self._audit_logs.insert_one(
            {
                "user_id": user_id,
                "resource_type": "transaction",
                "resource_id": resource_id,
                "action": action,
                "summary": summary,
                "changes": changes,
                "created_at": now_utc,
            }
        )

    async def list_audit_logs(
        self, *, user_id: ObjectId, resource_id: ObjectId, limit: int = 50
    ) -> list[dict[str, Any]]:
        return (
            await self._audit_logs.find(
                {
                    "user_id": user_id,
                    "resource_type": "transaction",
                    "resource_id": resource_id,
                }
            )
            .sort("created_at", DESCENDING)
            .to_list(length=limit)
        )

    async def create_saved_filter(self, doc: dict[str, Any]) -> dict[str, Any]:
        if doc.get("is_default"):
            await self._saved_filters.update_many(
                {"user_id": doc["user_id"]}, {"$set": {"is_default": False}}
            )
        result = await self._saved_filters.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def list_saved_filters(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return (
            await self._saved_filters.find({"user_id": user_id})
            .sort("created_at", DESCENDING)
            .to_list(length=100)
        )

    async def find_saved_filter_by_name(
        self, *, user_id: ObjectId, name_normalized: str
    ) -> dict[str, Any] | None:
        return await self._saved_filters.find_one(
            {"user_id": user_id, "name_normalized": name_normalized}
        )

    async def update_saved_filter(
        self,
        *,
        user_id: ObjectId,
        filter_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        if updates.get("is_default") is True:
            await self._saved_filters.update_many(
                {"user_id": user_id}, {"$set": {"is_default": False}}
            )
        return await self._saved_filters.find_one_and_update(
            {"_id": filter_id, "user_id": user_id},
            {"$set": updates},
            return_document=True,
        )

    async def delete_saved_filter(self, *, user_id: ObjectId, filter_id: ObjectId) -> bool:
        result = await self._saved_filters.delete_one({"_id": filter_id, "user_id": user_id})
        return result.deleted_count > 0
