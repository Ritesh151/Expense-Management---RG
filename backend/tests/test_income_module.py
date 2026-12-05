import asyncio
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_auth_repository,
    get_dashboard_repository,
    get_income_repository,
)
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.income_repository import DEFAULT_INCOME_CATEGORIES
from app.services.income_service import IncomeService
from tests.test_auth_security import InMemoryDatabase
from tests.test_dashboard_financials import FakeDashboardRepository


class FakeIncomeRepository:
    def __init__(self, db: InMemoryDatabase) -> None:
        self._db = db

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, str]:
        doc = await self._db["user_settings"].find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC"}
        return {
            "default_currency": str(doc.get("default_currency", "USD")).upper(),
            "timezone": str(doc.get("timezone", "UTC")),
        }

    async def ensure_default_income_categories(self, user_id: ObjectId) -> None:
        existing = [
            c
            for c in self._db["categories"].docs
            if c["user_id"] == user_id
            and c.get("type") == "income"
            and not c.get("is_deleted", False)
        ]
        if existing:
            return
        now = datetime.now(UTC)
        for name, desc, icon, color in DEFAULT_INCOME_CATEGORIES:
            self._db["categories"].docs.append(
                {
                    "_id": ObjectId(),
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
            )

    async def ensure_default_account(self, user_id: ObjectId, currency: str) -> None:
        existing = [
            a
            for a in self._db["accounts"].docs
            if a["user_id"] == user_id
            and not a.get("is_deleted", False)
            and not a.get("is_archived", False)
        ]
        if existing:
            return
        now = datetime.now(UTC)
        self._db["accounts"].docs.append(
            {
                "_id": ObjectId(),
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
        return [
            dict(a)
            for a in self._db["accounts"].docs
            if a["user_id"] == user_id
            and not a.get("is_deleted", False)
            and not a.get("is_archived", False)
        ]

    async def find_account(
        self, *, user_id: ObjectId, account_id: ObjectId
    ) -> dict[str, Any] | None:
        for a in self._db["accounts"].docs:
            if (
                a["_id"] == account_id
                and a["user_id"] == user_id
                and not a.get("is_deleted", False)
                and not a.get("is_archived", False)
            ):
                return dict(a)
        return None

    async def list_income_categories(self, user_id: ObjectId) -> list[dict[str, Any]]:
        rows = [
            dict(c)
            for c in self._db["categories"].docs
            if c["user_id"] == user_id
            and c.get("type") == "income"
            and not c.get("is_deleted", False)
        ]
        rows.sort(key=lambda c: str(c["name"]))
        return rows

    async def find_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and c.get("type") == "income"
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

    async def find_income_category_by_name(
        self, *, user_id: ObjectId, name: str
    ) -> dict[str, Any] | None:
        norm = name.strip().lower()
        for c in self._db["categories"].docs:
            if (
                c["user_id"] == user_id
                and c.get("type") == "income"
                and c.get("name_normalized") == norm
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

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
            "_id": ObjectId(),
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
        self._db["categories"].docs.append(doc)
        return dict(doc)

    async def update_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and c.get("type") == "income"
                and not c.get("is_deleted", False)
            ):
                c.update(updates)
                return dict(c)
        return None

    async def category_in_use(self, *, user_id: ObjectId, category_id: ObjectId) -> bool:
        return any(
            tx["user_id"] == user_id
            and tx.get("category_id") == category_id
            and not tx.get("is_deleted", False)
            for tx in self._db["transactions"].docs
        )

    async def soft_delete_income_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> bool:
        for c in self._db["categories"].docs:
            if c["_id"] == category_id and c["user_id"] == user_id and not c.get("is_deleted", False):
                c["is_deleted"] = True
                return True
        return False

    async def create_income(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["transactions"].docs.append(copy)
        return dict(copy)

    async def find_income_by_id(
        self, *, user_id: ObjectId, income_id: ObjectId
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == income_id
                and tx["user_id"] == user_id
                and tx.get("type") == "income"
                and not tx.get("is_deleted", False)
            ):
                return dict(tx)
        return None

    async def update_income(
        self, *, user_id: ObjectId, income_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == income_id
                and tx["user_id"] == user_id
                and tx.get("type") == "income"
                and not tx.get("is_deleted", False)
            ):
                tx.update(updates)
                tx["updated_at"] = datetime.now(UTC)
                return dict(tx)
        return None

    async def soft_delete_income(self, *, user_id: ObjectId, income_id: ObjectId) -> bool:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == income_id
                and tx["user_id"] == user_id
                and tx.get("type") == "income"
                and not tx.get("is_deleted", False)
            ):
                tx["is_deleted"] = True
                tx["status"] = "reversed"
                tx["deleted_at"] = datetime.now(UTC)
                return True
        return False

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
        rows = [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("type") == "income"
            and not tx.get("is_deleted", False)
        ]
        if q:
            ql = q.strip().lower()
            rows = [r for r in rows if ql in str(r.get("title", "")).lower()]
        if category_id is not None:
            rows = [r for r in rows if r.get("category_id") == category_id]
        if account_id is not None:
            rows = [r for r in rows if r.get("account_id") == account_id]
        if start_utc is not None:
            rows = [r for r in rows if r["occurred_at"] >= start_utc]
        if end_utc is not None:
            rows = [r for r in rows if r["occurred_at"] < end_utc]
        if min_amount_minor is not None:
            rows = [r for r in rows if int(r["amount_minor"]) >= min_amount_minor]
        if max_amount_minor is not None:
            rows = [r for r in rows if int(r["amount_minor"]) <= max_amount_minor]

        rows.sort(key=lambda r: r.get(sort_by, r["occurred_at"]), reverse=sort_order < 0)
        total = len(rows)
        start = (page - 1) * page_size
        return rows[start : start + page_size], total

    async def list_all_posted_income_for_summary(
        self, *, user_id: ObjectId, currency: str
    ) -> list[dict[str, Any]]:
        return [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("type") == "income"
            and tx.get("status") == "posted"
            and not tx.get("is_deleted", False)
            and tx.get("currency") == currency
        ]

    async def create_recurring_income(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["recurring_transactions"].docs.append(copy)
        return dict(copy)

    async def list_recurring_income(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._db["recurring_transactions"].docs
            if r["user_id"] == user_id
            and r.get("type") == "income"
            and not r.get("is_deleted", False)
        ]

    async def update_recurring_income(
        self, *, user_id: ObjectId, recurring_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for r in self._db["recurring_transactions"].docs:
            if r["_id"] == recurring_id and r["user_id"] == user_id and not r.get("is_deleted", False):
                r.update(updates)
                return dict(r)
        return None

    async def soft_delete_recurring_income(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> bool:
        for r in self._db["recurring_transactions"].docs:
            if r["_id"] == recurring_id and r["user_id"] == user_id and not r.get("is_deleted", False):
                r["is_deleted"] = True
                r["is_active"] = False
                return True
        return False

    async def list_due_recurring_income(self, now_utc: datetime) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._db["recurring_transactions"].docs
            if r.get("type") == "income"
            and r.get("is_active", True)
            and not r.get("is_deleted", False)
            and r["next_occurrence"] <= now_utc
        ]

    async def insert_recurring_occurrence_idempotent(self, tx_doc: dict[str, Any]) -> bool:
        for tx in self._db["transactions"].docs:
            if (
                tx.get("recurring_source_id") == tx_doc["recurring_source_id"]
                and tx.get("scheduled_for_utc") == tx_doc["scheduled_for_utc"]
                and not tx.get("is_deleted", False)
            ):
                return False
        copy = dict(tx_doc)
        copy["_id"] = ObjectId()
        self._db["transactions"].docs.append(copy)
        return True

    async def advance_recurring_next_occurrence(
        self,
        *,
        recurring_id: ObjectId,
        expected_next_utc: datetime,
        new_next_utc: datetime | None,
        still_active: bool,
    ) -> bool:
        for r in self._db["recurring_transactions"].docs:
            if (
                r["_id"] == recurring_id
                and r["next_occurrence"] == expected_next_utc
                and not r.get("is_deleted", False)
            ):
                r["is_active"] = still_active
                if new_next_utc is not None:
                    r["next_occurrence"] = new_next_utc
                return True
        return False


@pytest.fixture
def fake_db() -> InMemoryDatabase:
    return InMemoryDatabase()


@pytest.fixture
def client(fake_db: InMemoryDatabase) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    settings = Settings(
        APP_ENV="test",
        APP_NAME="Expense Manager Test",
        API_V1_PREFIX="/api/v1",
        MONGODB_URI="mongodb://localhost:27017",
        MONGODB_DATABASE="expense_manager_test",
        JWT_SECRET_KEY="test-only-jwt-secret-key-with-at-least-32-characters-1234",
        SMTP_ENABLED=False,
    )
    auth_repo = AuthRepository(fake_db)  # type: ignore[arg-type]
    dash_repo = FakeDashboardRepository(fake_db)
    inc_repo = FakeIncomeRepository(fake_db)

    with (
        patch("app.main.db_manager.connect", new=AsyncMock()),
        patch("app.main.db_manager.close", new=AsyncMock()),
        patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)),
        patch("app.main.db_manager.get_database", return_value=fake_db),
        patch("app.main.ensure_indexes", new=AsyncMock()),
    ):
        app = create_app(settings)
        app.dependency_overrides[get_auth_repository] = lambda: auth_repo
        app.dependency_overrides[get_dashboard_repository] = lambda: dash_repo
        app.dependency_overrides[get_income_repository] = lambda: inc_repo
        with TestClient(app) as test_client:
            yield test_client


def _register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Income User",
            "email": email,
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
            "terms_accepted": True,
        },
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass1!"},
    )
    return str(login.cookies.get("csrf_token"))


def test_income_crud_balance_consistency_and_cross_user_isolation(client: TestClient) -> None:
    csrf_a = _register_and_login(client, "usera_inc@example.com")
    cats = client.get("/api/v1/income/categories").json()["data"]["categories"]
    accts = client.get("/api/v1/income/accounts").json()["data"]["accounts"]
    assert len(cats) == 11
    salary_id = next(c["id"] for c in cats if c["name"] == "Salary")
    refund_id = next(c["id"] for c in cats if c["name"] == "Refund")
    acct_id = accts[0]["id"]

    bad_amt = client.post(
        "/api/v1/income",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Zero",
            "amount_minor": 0,
            "category_id": salary_id,
            "account_id": acct_id,
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    assert bad_amt.status_code == 422

    created = client.post(
        "/api/v1/income",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "December Salary",
            "amount_minor": 500_000,
            "category_id": salary_id,
            "account_id": acct_id,
            "payment_method": "direct_deposit",
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    assert created.status_code == 201
    income_id = created.json()["data"]["income"]["id"]

    refund_res = client.post(
        "/api/v1/income",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Store Refund",
            "amount_minor": 5_000,
            "category_id": refund_id,
            "account_id": acct_id,
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    assert refund_res.status_code == 201
    assert refund_res.json()["data"]["income"]["is_refund"] is True

    dash = client.get("/api/v1/dashboard/summary").json()["data"]
    assert dash["total_balance"]["current_minor"] == 505_000

    summary = client.get("/api/v1/income/summary").json()["data"]
    assert summary["total_income_minor"] == 500_000
    assert summary["refunds_minor"] == 5_000

    upd = client.patch(
        f"/api/v1/income/{income_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"amount_minor": 550_000},
    )
    assert upd.status_code == 200
    assert client.get("/api/v1/dashboard/summary").json()["data"]["total_balance"]["current_minor"] == 555_000

    csrf_b = _register_and_login(client, "userb_inc@example.com")
    assert client.get(f"/api/v1/income/{income_id}").status_code == 404
    assert (
        client.delete(f"/api/v1/income/{income_id}", headers={"X-CSRF-Token": csrf_b}).status_code
        == 404
    )

    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "usera_inc@example.com", "password": "StrongPass1!"},
    )
    csrf_a2 = str(login_a.cookies.get("csrf_token"))
    assert client.delete(f"/api/v1/income/{income_id}", headers={"X-CSRF-Token": csrf_a2}).status_code == 200
    assert client.get("/api/v1/dashboard/summary").json()["data"]["total_balance"]["current_minor"] == 5_000


def test_duplicate_category_prevention_and_filtering(client: TestClient) -> None:
    csrf = _register_and_login(client, "cat_filter@example.com")
    cats = client.get("/api/v1/income/categories").json()["data"]["categories"]
    accts = client.get("/api/v1/income/accounts").json()["data"]["accounts"]
    salary_id = next(c["id"] for c in cats if c["name"] == "Salary")
    acct_id = accts[0]["id"]

    dup = client.post(
        "/api/v1/income/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "salary", "color": "#548466"},
    )
    assert dup.status_code == 409

    for i in range(5):
        client.post(
            "/api/v1/income",
            headers={"X-CSRF-Token": csrf},
            json={
                "title": f"Paycheck {i}",
                "amount_minor": (i + 1) * 10_000,
                "category_id": salary_id,
                "account_id": acct_id,
                "occurred_at": (datetime.now(UTC) - timedelta(days=i)).isoformat(),
            },
        )

    page1 = client.get("/api/v1/income?page=1&page_size=2&q=Paycheck").json()["data"]
    assert len(page1["items"]) == 2
    assert page1["total_items"] == 5


@pytest.mark.asyncio
async def test_recurring_income_idempotency_and_concurrent_processing(
    fake_db: InMemoryDatabase,
) -> None:
    repo = FakeIncomeRepository(fake_db)
    service = IncomeService(repo)  # type: ignore[arg-type]
    uid = ObjectId()

    await repo.ensure_default_income_categories(uid)
    await repo.ensure_default_account(uid, "USD")
    cats = await repo.list_income_categories(uid)
    accts = await repo.list_active_accounts(uid)

    from app.schemas.income import RecurringIncomeCreate
    from app.utils.recurrence import RecurringFrequency

    await service.create_recurring(
        user_id=uid,
        payload=RecurringIncomeCreate(
            title="Monthly Salary",
            amount_minor=400_000,
            category_id=str(cats[0]["_id"]),
            account_id=str(accts[0]["_id"]),
            frequency=RecurringFrequency.MONTHLY,
            start_date=datetime.now(UTC) - timedelta(minutes=5),
        ),
    )

    c1, c2 = await asyncio.gather(
        service.process_due_recurring_income(),
        service.process_due_recurring_income(),
    )
    assert c1 + c2 == 1
    assert len(fake_db["transactions"].docs) == 1

