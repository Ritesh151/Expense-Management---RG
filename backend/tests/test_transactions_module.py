import re
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import get_auth_repository, get_transaction_repository
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.transaction_repository import TransactionRepository
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase


class FakeTransactionRepository(TransactionRepository):
    """In-memory TransactionRepository supporting search, filters, and stable sorting."""

    def __init__(self, db: InMemoryDatabase) -> None:
        super().__init__(db)  # type: ignore[arg-type]

    async def find_matching_category_ids_by_name(
        self, *, user_id: ObjectId, escaped_regex: str
    ) -> list[ObjectId]:
        pat = re.compile(escaped_regex, re.IGNORECASE)
        return [
            c["_id"]
            for c in self._categories.docs
            if not c.get("is_deleted", False)
            and (c.get("user_id") == user_id or (c.get("user_id") is None and c.get("is_system")))
            and pat.search(str(c.get("name", "")))
        ]

    async def find_matching_account_ids_by_name(
        self, *, user_id: ObjectId, escaped_regex: str
    ) -> list[ObjectId]:
        pat = re.compile(escaped_regex, re.IGNORECASE)
        return [
            a["_id"]
            for a in self._accounts.docs
            if a.get("user_id") == user_id
            and not a.get("is_deleted", False)
            and pat.search(str(a.get("name", "")))
        ]

    async def lookup_categories_map(
        self, *, user_id: ObjectId, category_ids: list[ObjectId]
    ) -> dict[ObjectId, dict[str, Any]]:
        id_set = set(category_ids)
        return {
            c["_id"]: c
            for c in self._categories.docs
            if c["_id"] in id_set
            and (c.get("user_id") == user_id or (c.get("user_id") is None and c.get("is_system")))
        }

    async def lookup_accounts_map(
        self, *, user_id: ObjectId, account_ids: list[ObjectId]
    ) -> dict[ObjectId, dict[str, Any]]:
        id_set = set(account_ids)
        return {
            a["_id"]: a
            for a in self._accounts.docs
            if a["_id"] in id_set and a.get("user_id") == user_id
        }

    async def find_category_for_user(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        for c in self._categories.docs:
            if (
                c["_id"] == category_id
                and not c.get("is_deleted", False)
                and (
                    c.get("user_id") == user_id or (c.get("user_id") is None and c.get("is_system"))
                )
            ):
                return c
        return None

    async def delete_saved_filter(self, *, user_id: ObjectId, filter_id: ObjectId) -> bool:
        before = len(self._saved_filters.docs)
        self._saved_filters.docs = [
            d
            for d in self._saved_filters.docs
            if not (d.get("_id") == filter_id and d.get("user_id") == user_id)
        ]
        return len(self._saved_filters.docs) < before

    async def find_transactions_by_ids(
        self, *, user_id: ObjectId, transaction_ids: list[ObjectId]
    ) -> list[dict[str, Any]]:
        id_set = set(transaction_ids)
        return [
            t
            for t in self._transactions.docs
            if t["_id"] in id_set and t.get("user_id") == user_id and not t.get("is_deleted", False)
        ]

    def _matches_doc(self, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for k, v in query.items():
            if k == "$and":
                if not all(self._matches_doc(doc, sub) for sub in v):
                    return False
                continue
            if k == "$or":
                if not any(self._matches_doc(doc, sub) for sub in v):
                    return False
                continue
            val = doc.get(k)
            if isinstance(v, dict):
                if "$ne" in v and val == v["$ne"]:
                    return False
                if "$gte" in v:
                    cmp_v = val
                    if isinstance(cmp_v, datetime) and cmp_v.tzinfo is None:
                        cmp_v = cmp_v.replace(tzinfo=UTC)
                    if cmp_v is None or cmp_v < v["$gte"]:
                        return False
                if "$lt" in v:
                    cmp_v = val
                    if isinstance(cmp_v, datetime) and cmp_v.tzinfo is None:
                        cmp_v = cmp_v.replace(tzinfo=UTC)
                    if cmp_v is None or cmp_v >= v["$lt"]:
                        return False
                if "$lte" in v and (val is None or val > v["$lte"]):
                    return False
                if "$in" in v and val not in v["$in"]:
                    return False
                if "$regex" in v:
                    pat = re.compile(v["$regex"], re.IGNORECASE)
                    if isinstance(val, list):
                        if not any(pat.search(str(item)) for item in val):
                            return False
                    elif not pat.search(str(val or "")):
                        return False
            else:
                if val != v:
                    return False
        return True

    def _filter_and_sort(self, query: dict[str, Any], sort_key: str) -> list[dict[str, Any]]:
        matched = [d for d in self._transactions.docs if self._matches_doc(d, query)]
        if sort_key == "oldest":
            matched.sort(key=lambda d: (d["occurred_at"], str(d["_id"])))
        elif sort_key == "highest_amount":
            matched.sort(key=lambda d: (d["amount_minor"], str(d["_id"])), reverse=True)
        elif sort_key == "lowest_amount":
            matched.sort(key=lambda d: (d["amount_minor"], str(d["_id"])))
        elif sort_key == "title_asc":
            matched.sort(key=lambda d: (str(d.get("title", "")), str(d["_id"])))
        elif sort_key == "recently_updated":
            matched.sort(
                key=lambda d: (d.get("updated_at", d["occurred_at"]), str(d["_id"])),
                reverse=True,
            )
        else:
            matched.sort(key=lambda d: (d["occurred_at"], str(d["_id"])), reverse=True)
        return matched

    async def list_transactions(
        self,
        *,
        query: dict[str, Any],
        sort_key: str,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        matched = self._filter_and_sort(query, sort_key)
        skip = (page - 1) * page_size
        return matched[skip : skip + page_size], len(matched)

    async def list_all_matching_for_summary(
        self, *, query: dict[str, Any], limit: int = 5000
    ) -> list[dict[str, Any]]:
        return self._filter_and_sort(query, "newest")[:limit]


@pytest.fixture()
def tx_client() -> Generator[tuple[TestClient, InMemoryDatabase], None, None]:
    rate_limiter.reset()
    db = InMemoryDatabase()
    settings = Settings(
        APP_ENV="test",
        APP_NAME="Expense Manager Test",
        API_V1_PREFIX="/api/v1",
        MONGODB_URI="mongodb://localhost:27017",
        MONGODB_DATABASE="expense_manager_test",
        JWT_SECRET_KEY="test-only-jwt-secret-key-with-at-least-32-characters-1234",
        SMTP_ENABLED=False,
    )
    app = create_app(settings)
    app.dependency_overrides[get_auth_repository] = lambda: AuthRepository(db)  # type: ignore[arg-type]
    app.dependency_overrides[get_transaction_repository] = lambda: FakeTransactionRepository(db)

    with (
        patch("app.main.db_manager.connect", new=AsyncMock()),
        patch("app.main.db_manager.close", new=AsyncMock()),
        patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)),
        patch("app.main.db_manager.get_database", return_value=db),
        patch("app.main.ensure_indexes", new=AsyncMock()),
        TestClient(app) as client,
    ):
        yield client, db


def _register_and_login(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "full_name": "Tx User",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201
    user_id = res.json()["data"]["user"]["id"]
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200
    return user_id, {"X-CSRF-Token": login.cookies.get("csrf_token") or ""}


def test_unified_transactions_filters_search_sorting_edit_reversal_and_audit(
    tx_client: tuple[TestClient, InMemoryDatabase],
) -> None:
    client, db = tx_client
    user1_id, csrf1 = _register_and_login(client, "tx-owner@example.com")
    u1 = ObjectId(user1_id)
    now = datetime.now(UTC)

    cat_food = ObjectId()
    cat_travel = ObjectId()
    cat_salary = ObjectId()
    acct_bank = ObjectId()
    acct_card = ObjectId()

    db["categories"].docs.extend(
        [
            {
                "_id": cat_food,
                "user_id": u1,
                "name": "Groceries",
                "type": "expense",
                "color": "#577A62",
                "is_deleted": False,
            },
            {
                "_id": cat_travel,
                "user_id": u1,
                "name": "Travel",
                "type": "expense",
                "color": "#3B6E8C",
                "is_deleted": False,
            },
            {
                "_id": cat_salary,
                "user_id": u1,
                "name": "Salary",
                "type": "income",
                "color": "#2F5D50",
                "is_deleted": False,
            },
        ]
    )
    db["accounts"].docs.extend(
        [
            {"_id": acct_bank, "user_id": u1, "name": "Checking", "is_deleted": False},
            {"_id": acct_card, "user_id": u1, "name": "Platinum Card", "is_deleted": False},
        ]
    )

    tx_inc = ObjectId()
    tx_exp1 = ObjectId()
    tx_exp2 = ObjectId()
    tx_txf_out = ObjectId()
    txf_group = ObjectId()

    db["transactions"].docs.extend(
        [
            {
                "_id": tx_inc,
                "user_id": u1,
                "type": "income",
                "status": "posted",
                "is_deleted": False,
                "title": "Monthly Payroll",
                "amount_minor": 300000,
                "currency": "USD",
                "category_id": cat_salary,
                "account_id": acct_bank,
                "payment_method": "direct_deposit",
                "occurred_at": now - timedelta(days=2),
                "created_at": now - timedelta(days=2),
                "updated_at": now - timedelta(days=2),
            },
            {
                "_id": tx_exp1,
                "user_id": u1,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "title": "Whole Foods Market",
                "merchant": "Whole Foods",
                "amount_minor": 8500,
                "currency": "USD",
                "category_id": cat_food,
                "account_id": acct_card,
                "payment_method": "card",
                "tags": ["organic", "weekly"],
                "occurred_at": now - timedelta(days=1),
                "created_at": now - timedelta(days=1),
                "updated_at": now - timedelta(days=1),
            },
            {
                "_id": tx_exp2,
                "user_id": u1,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "title": "Airport Taxi",
                "merchant": "Uber",
                "amount_minor": 4500,
                "currency": "INR",
                "category_id": cat_travel,
                "account_id": acct_bank,
                "occurred_at": now,
                "created_at": now,
                "updated_at": now,
            },
            {
                "_id": tx_txf_out,
                "user_id": u1,
                "type": "transfer",
                "transfer_group_id": txf_group,
                "transfer_direction": "out",
                "counterparty_account_id": acct_card,
                "status": "posted",
                "is_deleted": False,
                "title": "Card Payment",
                "amount_minor": 50000,
                "currency": "USD",
                "account_id": acct_bank,
                "occurred_at": now - timedelta(hours=4),
                "created_at": now - timedelta(hours=4),
                "updated_at": now - timedelta(hours=4),
            },
        ]
    )

    # List & multi-currency warning + transfer excluded from income/expense totals
    list_res = client.get("/api/v1/transactions")
    assert list_res.status_code == 200
    body = list_res.json()["data"]
    assert body["total_items"] == 4
    assert body["summary"]["multi_currency_warning"] is True
    assert body["summary"]["total_income_minor"] == 300000
    assert body["summary"]["total_expenses_minor"] == 8500
    assert body["summary"]["total_transfers_minor"] == 50000

    # Safe regex search (even with regex metacharacters)
    search_res = client.get("/api/v1/transactions/search?q=Whole+Foods")
    assert search_res.status_code == 200
    assert search_res.json()["data"]["total_items"] == 1
    bad_regex_search = client.get("/api/v1/transactions/search?q=[unclosed(")
    assert bad_regex_search.status_code == 200
    assert bad_regex_search.json()["data"]["total_items"] == 0

    # Combined filters + highest_amount sort
    filtered = client.get(
        "/api/v1/transactions?kind=expense&currency=USD&min_amount_minor=5000&sort=highest_amount"
    )
    assert filtered.status_code == 200
    assert filtered.json()["data"]["total_items"] == 1
    assert filtered.json()["data"]["items"][0]["id"] == str(tx_exp1)

    # Saved filters CRUD
    sf_create = client.post(
        "/api/v1/transactions/saved-filters",
        headers=csrf1,
        json={
            "name": "USD Expenses",
            "is_default": True,
            "filters": {"kind": "expense", "currency": "USD", "sort": "highest_amount"},
        },
    )
    assert sf_create.status_code == 201
    sf_id = sf_create.json()["data"]["saved_filter"]["id"]
    sf_list = client.get("/api/v1/transactions/saved-filters").json()["data"]["saved_filters"]
    assert len(sf_list) == 1

    # Edit transaction + check audit history
    patch_res = client.patch(
        f"/api/v1/transactions/{tx_exp1}",
        headers=csrf1,
        json={"notes": "Verified receipt", "amount_minor": 9000},
    )
    assert patch_res.status_code == 200
    detail = client.get(f"/api/v1/transactions/{tx_exp1}").json()["data"]
    assert detail["transaction"]["amount_minor"] == 9000
    assert len(detail["audit_history"]) == 1

    # Bulk action: reassign category reports partial success/failure safely
    bulk_res = client.post(
        "/api/v1/transactions/bulk-actions",
        headers=csrf1,
        json={
            "transaction_ids": [str(tx_exp1), str(tx_inc), str(tx_txf_out)],
            "action": "reassign_category",
            "category_id": str(cat_travel),
        },
    )
    assert bulk_res.status_code == 200
    bulk_data = bulk_res.json()["data"]
    assert bulk_data["succeeded_ids"] == [str(tx_exp1)]
    assert len(bulk_data["failed"]) == 2

    # Reverse transaction + confirm immutable afterward
    rev_res = client.post(
        f"/api/v1/transactions/{tx_exp1}/reverse",
        headers=csrf1,
        json={"reason": "Duplicate charge"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["data"]["transaction"]["status"] == "reversed"
    blocked_edit = client.patch(
        f"/api/v1/transactions/{tx_exp1}",
        headers=csrf1,
        json={"title": "Should Fail"},
    )
    assert blocked_edit.status_code == 400

    # Delete saved filter
    del_sf = client.delete(f"/api/v1/transactions/saved-filters/{sf_id}", headers=csrf1)
    assert del_sf.status_code == 200

    # Cross-user isolation
    _register_and_login(client, "tx-other@example.com")
    assert client.get(f"/api/v1/transactions/{tx_exp1}").status_code == 404
