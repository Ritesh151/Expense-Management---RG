from collections import defaultdict
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import (
    get_auth_repository,
    get_budget_repository,
)
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.budget_repository import BudgetRepository
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase


class FakeBudgetRepository(BudgetRepository):
    """In-memory BudgetRepository with exact Python aggregation for unit tests."""

    def __init__(self, db: InMemoryDatabase) -> None:
        super().__init__(db)  # type: ignore[arg-type]

    async def find_categories_for_user(
        self,
        *,
        user_id: ObjectId,
        category_ids: list[ObjectId],
    ) -> list[dict[str, Any]]:
        if not category_ids:
            return []
        id_set = set(category_ids)
        return [
            c
            for c in self._categories.docs
            if c["_id"] in id_set
            and not c.get("is_deleted", False)
            and (c.get("user_id") == user_id or (c.get("user_id") is None and c.get("is_system")))
        ]

    async def lookup_categories_map(
        self,
        *,
        user_id: ObjectId,
        category_ids: list[ObjectId],
    ) -> dict[ObjectId, dict[str, Any]]:
        if not category_ids:
            return {}
        id_set = set(category_ids)
        return {
            c["_id"]: c
            for c in self._categories.docs
            if c["_id"] in id_set
            and (c.get("user_id") == user_id or (c.get("user_id") is None and c.get("is_system")))
        }

    async def find_accounts_for_user(
        self,
        *,
        user_id: ObjectId,
        account_ids: list[ObjectId],
    ) -> list[dict[str, Any]]:
        if not account_ids:
            return []
        id_set = set(account_ids)
        return [
            a
            for a in self._accounts.docs
            if a["_id"] in id_set and a.get("user_id") == user_id and not a.get("is_deleted", False)
        ]

    async def lookup_accounts_map(
        self,
        *,
        user_id: ObjectId,
        account_ids: list[ObjectId],
    ) -> dict[ObjectId, dict[str, Any]]:
        if not account_ids:
            return {}
        id_set = set(account_ids)
        return {
            a["_id"]: a
            for a in self._accounts.docs
            if a["_id"] in id_set and a.get("user_id") == user_id
        }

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
        target_set = {str(cid) for cid in category_ids}
        for doc in self._budgets.docs:
            if (
                doc.get("user_id") != user_id
                or doc.get("is_deleted", False)
                or doc.get("status") != "active"
                or doc.get("budget_type") != budget_type
                or doc.get("currency") != currency
            ):
                continue
            if exclude_budget_id is not None and doc["_id"] == exclude_budget_id:
                continue
            if doc["start_date"] <= end_date_str and doc["end_date"] >= start_date_str:
                doc_set = {str(cid) for cid in doc.get("category_ids", [])}
                if (not target_set and not doc_set) or (
                    target_set and doc_set and (target_set & doc_set)
                ):
                    return doc
        return None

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
        cat_set = set(category_ids)
        acct_set = set(account_ids)
        items: list[dict[str, Any]] = []
        for tx in self._transactions.docs:
            if (
                tx.get("user_id") != user_id
                or tx.get("is_deleted", False)
                or tx.get("status") != "posted"
                or tx.get("currency") != currency
                or tx.get("exclude_from_budget") is True
                or tx.get("excluded_from_reports") is True
            ):
                continue
            is_expense_or_refund = tx.get("type") == "expense" or (
                tx.get("type") == "income" and tx.get("is_refund") is True
            )
            if not is_expense_or_refund:
                continue
            occ: datetime = tx["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            if not (start_utc <= occ < end_utc):
                continue
            if cat_set and tx.get("category_id") not in cat_set:
                continue
            if acct_set and tx.get("account_id") not in acct_set:
                continue
            items.append(tx)
        items.sort(key=lambda d: d["occurred_at"], reverse=True)
        return items[:limit]

    async def upsert_user_settings(
        self,
        *,
        user_id: ObjectId,
        updates: dict[str, Any],
        now_utc: datetime,
    ) -> dict[str, Any]:
        existing = await self._settings.find_one({"user_id": user_id})
        if existing is None:
            await self._settings.insert_one(
                {"user_id": user_id, **updates, "created_at": now_utc, "updated_at": now_utc}
            )
        else:
            await self._settings.update_one(
                {"user_id": user_id},
                {"$set": {**updates, "updated_at": now_utc}},
            )
        return await self.get_user_settings(user_id)

    async def create_alert_if_new(self, alert_doc: dict[str, Any]) -> dict[str, Any] | None:
        existing = await self._alerts.find_one(
            {
                "user_id": alert_doc["user_id"],
                "budget_id": alert_doc["budget_id"],
                "period_key": alert_doc["period_key"],
                "threshold_pct": alert_doc["threshold_pct"],
                "alert_type": alert_doc["alert_type"],
            }
        )
        if existing is not None:
            return None
        result = await self._alerts.insert_one(alert_doc)
        alert_doc["_id"] = result.inserted_id
        return alert_doc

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
        docs = await self._transactions.find(
            {
                "user_id": user_id,
                "is_deleted": False,
                "status": "posted",
                "currency": currency,
            }
        ).to_list(length=5000)

        cat_set = set(category_ids)
        acct_set = set(account_ids)
        gross_by_cat: dict[ObjectId | None, int] = defaultdict(int)
        refund_by_cat: dict[ObjectId | None, int] = defaultdict(int)
        total_gross = 0
        total_refund = 0

        for tx in docs:
            if tx.get("exclude_from_budget") is True or tx.get("excluded_from_reports") is True:
                continue
            occ: datetime = tx["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            if not (start_utc <= occ < end_utc):
                continue
            if cat_set and tx.get("category_id") not in cat_set:
                continue
            if acct_set and tx.get("account_id") not in acct_set:
                continue

            tx_type = tx.get("type")
            is_refund = bool(tx.get("is_refund", False))
            amt = int(tx["amount_minor"])
            cid = tx.get("category_id")
            if tx_type == "expense":
                total_gross += amt
                gross_by_cat[cid] += amt
            elif tx_type == "income" and is_refund:
                total_refund += amt
                refund_by_cat[cid] += amt

        by_cat: dict[ObjectId | None, int] = {}
        for cid in set(gross_by_cat.keys()) | set(refund_by_cat.keys()):
            by_cat[cid] = max(0, gross_by_cat[cid] - refund_by_cat[cid])
        return max(0, total_gross - total_refund), by_cat


@pytest.fixture()
def budget_client() -> Generator[tuple[TestClient, InMemoryDatabase], None, None]:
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
    app.dependency_overrides[get_budget_repository] = lambda: FakeBudgetRepository(db)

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
            "full_name": "Budget User",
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
    csrf = login.cookies.get("csrf_token") or ""
    return user_id, {"X-CSRF-Token": csrf}


def test_budget_lifecycle_tracking_refunds_transfers_and_alerts(
    budget_client: tuple[TestClient, InMemoryDatabase],
) -> None:
    client, db = budget_client
    user_id_str, csrf = _register_and_login(client, "budget-owner@example.com")
    user_oid = ObjectId(user_id_str)
    now = datetime.now(UTC)

    food_cat_id = ObjectId()
    archived_cat_id = ObjectId()
    acct_id = ObjectId()
    db["categories"].docs.extend(
        [
            {
                "_id": food_cat_id,
                "user_id": user_oid,
                "name": "Food",
                "type": "expense",
                "color": "#577A62",
                "icon": "utensils",
                "is_active": True,
                "is_deleted": False,
            },
            {
                "_id": archived_cat_id,
                "user_id": user_oid,
                "name": "Old Category",
                "type": "expense",
                "color": "#4A5568",
                "icon": "tag",
                "is_active": False,
                "is_deleted": False,
            },
        ]
    )
    db["accounts"].docs.append(
        {
            "_id": acct_id,
            "user_id": user_oid,
            "name": "Main Bank",
            "currency": "INR",
            "is_deleted": False,
            "is_archived": False,
        }
    )

    today = now.date()
    start_d = today.replace(day=1)
    end_d = today + timedelta(days=5)

    # Archived category must be rejected
    bad_cat_res = client.post(
        "/api/v1/budgets",
        headers=csrf,
        json={
            "name": "Archived Cat Budget",
            "budget_type": "category",
            "amount_minor": 500000,
            "currency": "INR",
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "category_ids": [str(archived_cat_id)],
        },
    )
    assert bad_cat_res.status_code == 400

    # Create Food category budget of ₹8,000.00 (800000 paise)
    create_res = client.post(
        "/api/v1/budgets",
        headers=csrf,
        json={
            "name": "Food Monthly",
            "budget_type": "category",
            "amount_minor": 800000,
            "currency": "INR",
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "frequency": "monthly",
            "category_ids": [str(food_cat_id)],
            "account_ids": [str(acct_id)],
            "alert_thresholds": [50, 75, 90, 100],
            "rollover_policy": "carry_unused",
        },
    )
    assert create_res.status_code == 201
    budget_id = create_res.json()["data"]["budget"]["id"]

    # Overlapping active budget for same type/category/currency -> 409
    overlap_res = client.post(
        "/api/v1/budgets",
        headers=csrf,
        json={
            "name": "Duplicate Food",
            "budget_type": "category",
            "amount_minor": 400000,
            "currency": "INR",
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "category_ids": [str(food_cat_id)],
        },
    )
    assert overlap_res.status_code == 409

    # Insert transactions:
    # + ₹7,000 posted expense (counts)
    # - ₹1,000 posted refund (reduces net spending to ₹6,000 -> 75%)
    # transfer ₹5,000 (excluded)
    # pending ₹3,000 (excluded)
    # excluded_from_reports ₹2,000 (excluded)
    db["transactions"].docs.extend(
        [
            {
                "_id": ObjectId(),
                "user_id": user_oid,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "currency": "INR",
                "amount_minor": 700000,
                "category_id": food_cat_id,
                "account_id": acct_id,
                "title": "Groceries",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": user_oid,
                "type": "income",
                "is_refund": True,
                "status": "posted",
                "is_deleted": False,
                "currency": "INR",
                "amount_minor": 100000,
                "category_id": food_cat_id,
                "account_id": acct_id,
                "title": "Grocery Refund",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": user_oid,
                "type": "transfer",
                "status": "posted",
                "is_deleted": False,
                "currency": "INR",
                "amount_minor": 500000,
                "category_id": food_cat_id,
                "account_id": acct_id,
                "title": "Self Transfer",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": user_oid,
                "type": "expense",
                "status": "pending",
                "is_deleted": False,
                "currency": "INR",
                "amount_minor": 300000,
                "category_id": food_cat_id,
                "account_id": acct_id,
                "title": "Scheduled Dinner",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": user_oid,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "exclude_from_budget": True,
                "currency": "INR",
                "amount_minor": 200000,
                "category_id": food_cat_id,
                "account_id": acct_id,
                "title": "Excluded Item",
                "occurred_at": now,
            },
        ]
    )

    summary_res = client.get(f"/api/v1/budgets/{budget_id}/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()["data"]
    assert summary["budget"]["spent_minor"] == 600000
    assert summary["budget"]["remaining_minor"] == 200000
    assert summary["budget"]["utilization_pct"] == 75.0
    assert len(summary["eligible_transactions"]) == 2

    # Alerts 50% and 75% should be generated once; re-fetching must not duplicate
    client.get(f"/api/v1/budgets/{budget_id}")
    alerts_res = client.get("/api/v1/budgets/alerts")
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()["data"]["alerts"]
    thresholds_triggered = sorted(a["threshold_pct"] for a in alerts)
    assert thresholds_triggered == [50, 75]

    # Duplicate with rollover carries unused ₹2,000 (200000 paise) into next month
    dup_res = client.post(
        f"/api/v1/budgets/{budget_id}/duplicate",
        headers=csrf,
        json={"apply_rollover": True},
    )
    assert dup_res.status_code == 201
    dup_budget = dup_res.json()["data"]["budget"]
    assert dup_budget["rollover_amount_minor"] == 200000
    assert dup_budget["effective_limit_minor"] == 1000000

    # Delete budget with history archives instead of deleting
    del_res = client.delete(f"/api/v1/budgets/{budget_id}", headers=csrf)
    assert del_res.status_code == 200
    assert "archived" in del_res.json()["data"]["message"].lower()


def test_budget_settings_analytics_timezone_and_cross_user_isolation(
    budget_client: tuple[TestClient, InMemoryDatabase],
) -> None:
    client, db = budget_client
    user1_id, csrf1 = _register_and_login(client, "user1-budget@example.com")

    # Update settings with timezone Asia/Kolkata
    settings_res = client.patch(
        "/api/v1/budgets/settings",
        headers=csrf1,
        json={
            "default_budget_currency": "USD",
            "default_alert_thresholds": [60, 90],
            "budget_notifications_enabled": True,
            "default_rollover_policy": "none",
            "week_starts_on": "monday",
            "timezone": "Asia/Kolkata",
        },
    )
    assert settings_res.status_code == 200
    assert settings_res.json()["data"]["settings"]["timezone"] == "Asia/Kolkata"

    # Weekly budget + timezone boundary test:
    # 2026-12-01 00:15 IST is 2026-11-30 18:45 UTC -> must fall inside Dec 1..Dec 7 IST!
    create_res = client.post(
        "/api/v1/budgets",
        headers=csrf1,
        json={
            "name": "Weekly Overall",
            "budget_type": "weekly",
            "amount_minor": 50000,
            "currency": "USD",
            "start_date": "2026-12-01",
            "end_date": "2026-12-07",
            "frequency": "weekly",
            "timezone": "Asia/Kolkata",
        },
    )
    assert create_res.status_code == 201
    b_id = create_res.json()["data"]["budget"]["id"]

    db["transactions"].docs.append(
        {
            "_id": ObjectId(),
            "user_id": ObjectId(user1_id),
            "type": "expense",
            "status": "posted",
            "is_deleted": False,
            "currency": "USD",
            "amount_minor": 12500,
            "title": "Midnight IST Coffee",
            "occurred_at": datetime(2026, 11, 30, 18, 45, tzinfo=UTC),
        }
    )

    get_res = client.get(f"/api/v1/budgets/{b_id}")
    assert get_res.status_code == 200
    assert get_res.json()["data"]["budget"]["spent_minor"] == 12500

    analytics_res = client.get("/api/v1/budgets/analytics?currency=USD")
    assert analytics_res.status_code == 200
    assert analytics_res.json()["data"]["total_spent_minor"] == 12500

    # User 2 cannot access User 1's budget
    _register_and_login(client, "user2-budget@example.com")
    forbidden_res = client.get(f"/api/v1/budgets/{b_id}")
    assert forbidden_res.status_code == 404
