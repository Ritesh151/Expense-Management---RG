import asyncio
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import (
    get_auth_repository,
    get_dashboard_repository,
    get_expense_repository,
    get_storage_service,
)
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.expense_repository import DEFAULT_EXPENSE_CATEGORIES
from app.services.expense_service import ExpenseService
from app.services.storage_service import PrivateStorageService
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase
from tests.test_dashboard_financials import FakeDashboardRepository


class FakeExpenseRepository:
    """In-memory async repository implementing ExpenseRepository contracts for testing."""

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

    async def ensure_default_expense_categories(self, user_id: ObjectId) -> None:
        existing = [
            c
            for c in self._db["categories"].docs
            if c["user_id"] == user_id
            and c.get("type") == "expense"
            and not c.get("is_deleted", False)
        ]
        if existing:
            return
        now = datetime.now(UTC)
        for name, desc, icon, color in DEFAULT_EXPENSE_CATEGORIES:
            self._db["categories"].docs.append(
                {
                    "_id": ObjectId(),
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
                "opening_balance_minor": 100_000,  # $1,000.00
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

    async def list_expense_categories(self, user_id: ObjectId) -> list[dict[str, Any]]:
        rows = [
            dict(c)
            for c in self._db["categories"].docs
            if c["user_id"] == user_id
            and c.get("type") == "expense"
            and not c.get("is_deleted", False)
        ]
        rows.sort(key=lambda c: str(c["name"]))
        return rows

    async def find_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and c.get("type") == "expense"
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

    async def find_expense_category_by_name(
        self, *, user_id: ObjectId, name: str
    ) -> dict[str, Any] | None:
        norm = name.strip().lower()
        for c in self._db["categories"].docs:
            if (
                c["user_id"] == user_id
                and c.get("type") == "expense"
                and c.get("name_normalized") == norm
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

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
            "_id": ObjectId(),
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
        self._db["categories"].docs.append(doc)
        return dict(doc)

    async def update_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and c.get("type") == "expense"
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

    async def soft_delete_expense_category(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> bool:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and not c.get("is_deleted", False)
            ):
                c["is_deleted"] = True
                return True
        return False

    async def create_expense(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["transactions"].docs.append(copy)
        return dict(copy)

    async def find_expense_by_id(
        self, *, user_id: ObjectId, expense_id: ObjectId
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == expense_id
                and tx["user_id"] == user_id
                and tx.get("type") == "expense"
                and not tx.get("is_deleted", False)
            ):
                return dict(tx)
        return None

    async def update_expense(
        self, *, user_id: ObjectId, expense_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == expense_id
                and tx["user_id"] == user_id
                and tx.get("type") == "expense"
                and not tx.get("is_deleted", False)
            ):
                tx.update(updates)
                tx["updated_at"] = datetime.now(UTC)
                return dict(tx)
        return None

    async def soft_delete_expense(self, *, user_id: ObjectId, expense_id: ObjectId) -> bool:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == expense_id
                and tx["user_id"] == user_id
                and tx.get("type") == "expense"
                and not tx.get("is_deleted", False)
            ):
                tx["is_deleted"] = True
                tx["status"] = "reversed"
                tx["deleted_at"] = datetime.now(UTC)
                return True
        return False

    async def add_attachment_metadata(
        self, *, user_id: ObjectId, expense_id: ObjectId, attachment_doc: dict[str, Any]
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == expense_id
                and tx["user_id"] == user_id
                and tx.get("type") == "expense"
                and not tx.get("is_deleted", False)
            ):
                tx.setdefault("attachments", []).append(attachment_doc)
                return dict(tx)
        return None

    async def remove_attachment_metadata(
        self, *, user_id: ObjectId, expense_id: ObjectId, attachment_id: str
    ) -> dict[str, Any] | None:
        for tx in self._db["transactions"].docs:
            if (
                tx["_id"] == expense_id
                and tx["user_id"] == user_id
                and not tx.get("is_deleted", False)
            ):
                tx["attachments"] = [
                    a for a in tx.get("attachments", []) if a["attachment_id"] != attachment_id
                ]
                return dict(tx)
        return None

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
        rows = [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("type") == "expense"
            and not tx.get("is_deleted", False)
        ]
        if q:
            ql = q.strip().lower()
            rows = [
                r
                for r in rows
                if ql in str(r.get("title", "")).lower()
                or ql in str(r.get("merchant") or "").lower()
            ]
        if category_id is not None:
            rows = [r for r in rows if r.get("category_id") == category_id]
        if account_id is not None:
            rows = [r for r in rows if r.get("account_id") == account_id]
        if payment_method:
            rows = [r for r in rows if r.get("payment_method") == payment_method]
        if tag:
            tl = tag.strip().lower()
            rows = [r for r in rows if tl in (r.get("tags") or [])]
        if start_utc is not None:
            rows = [r for r in rows if r["occurred_at"] >= start_utc]
        if end_utc is not None:
            rows = [r for r in rows if r["occurred_at"] < end_utc]
        if min_amount_minor is not None:
            rows = [r for r in rows if int(r["amount_minor"]) >= min_amount_minor]
        if max_amount_minor is not None:
            rows = [r for r in rows if int(r["amount_minor"]) <= max_amount_minor]

        rows.sort(key=lambda r: str(r.get(sort_by) or r["occurred_at"]), reverse=sort_order < 0)
        total = len(rows)
        start = (page - 1) * page_size
        return rows[start : start + page_size], total

    async def list_posted_expenses_and_refunds(
        self, *, user_id: ObjectId, currency: str
    ) -> list[dict[str, Any]]:
        return [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("status") == "posted"
            and not tx.get("is_deleted", False)
            and tx.get("currency") == currency
            and (
                tx.get("type") == "expense" or (tx.get("type") == "income" and tx.get("is_refund"))
            )
        ]

    async def create_recurring_expense(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["recurring_transactions"].docs.append(copy)
        return dict(copy)

    async def list_recurring_expenses(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._db["recurring_transactions"].docs
            if r["user_id"] == user_id
            and r.get("type") == "expense"
            and not r.get("is_deleted", False)
        ]

    async def find_recurring_by_id(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> dict[str, Any] | None:
        for r in self._db["recurring_transactions"].docs:
            if (
                r["_id"] == recurring_id
                and r["user_id"] == user_id
                and r.get("type") == "expense"
                and not r.get("is_deleted", False)
            ):
                return dict(r)
        return None

    async def update_recurring_expense(
        self, *, user_id: ObjectId, recurring_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for r in self._db["recurring_transactions"].docs:
            if (
                r["_id"] == recurring_id
                and r["user_id"] == user_id
                and not r.get("is_deleted", False)
            ):
                r.update(updates)
                return dict(r)
        return None

    async def soft_delete_recurring_expense(
        self, *, user_id: ObjectId, recurring_id: ObjectId
    ) -> bool:
        for r in self._db["recurring_transactions"].docs:
            if (
                r["_id"] == recurring_id
                and r["user_id"] == user_id
                and not r.get("is_deleted", False)
            ):
                r["is_deleted"] = True
                r["status"] = "cancelled"
                return True
        return False

    async def list_due_recurring_expenses(self, now_utc: datetime) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._db["recurring_transactions"].docs
            if r.get("type") == "expense"
            and r.get("status") == "active"
            and not r.get("is_deleted", False)
            and r["next_occurrence"] <= now_utc
        ]

    async def list_occurrences_for_user(self, user_id: ObjectId) -> list[dict[str, Any]]:
        return [
            dict(o)
            for o in self._db["recurring_occurrences"].docs
            if o["user_id"] == user_id and o["status"] in ("due", "scheduled")
        ]

    async def upsert_occurrence_idempotent(self, doc: dict[str, Any]) -> dict[str, Any] | None:
        for o in self._db["recurring_occurrences"].docs:
            if (
                o["recurring_id"] == doc["recurring_id"]
                and o["scheduled_for_utc"] == doc["scheduled_for_utc"]
            ):
                return None
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["recurring_occurrences"].docs.append(copy)
        return dict(copy)

    async def find_occurrence(
        self, *, user_id: ObjectId, recurring_id: ObjectId, occurrence_id: ObjectId
    ) -> dict[str, Any] | None:
        for o in self._db["recurring_occurrences"].docs:
            if (
                o["_id"] == occurrence_id
                and o["user_id"] == user_id
                and o["recurring_id"] == recurring_id
            ):
                return dict(o)
        return None

    async def mark_occurrence_status(
        self,
        *,
        occurrence_id: ObjectId,
        expected_statuses: list[str],
        new_status: str,
        transaction_id: ObjectId | None = None,
    ) -> dict[str, Any] | None:
        for o in self._db["recurring_occurrences"].docs:
            if o["_id"] == occurrence_id and o["status"] in expected_statuses:
                o["status"] = new_status
                if transaction_id is not None:
                    o["transaction_id"] = transaction_id
                return dict(o)
        return None

    async def insert_recurring_tx_idempotent(self, tx_doc: dict[str, Any]) -> ObjectId | None:
        for tx in self._db["transactions"].docs:
            if (
                tx.get("recurring_source_id") == tx_doc["recurring_source_id"]
                and tx.get("scheduled_for_utc") == tx_doc["scheduled_for_utc"]
                and not tx.get("is_deleted", False)
            ):
                return None
        copy = dict(tx_doc)
        oid = ObjectId()
        copy["_id"] = oid
        self._db["transactions"].docs.append(copy)
        return oid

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
                r["status"] = "active" if still_active else "paused"
                r["is_active"] = still_active
                if new_next_utc is not None:
                    r["next_occurrence"] = new_next_utc
                return True
        return False


@pytest.fixture
def fake_db() -> InMemoryDatabase:
    return InMemoryDatabase()


@pytest.fixture
def client(fake_db: InMemoryDatabase, tmp_path: Path) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    settings = Settings(
        APP_ENV="test",
        APP_NAME="Expense Manager Test",
        API_V1_PREFIX="/api/v1",
        MONGODB_URI="mongodb://localhost:27017",
        MONGODB_DATABASE="expense_manager_test",
        JWT_SECRET_KEY="test-only-jwt-secret-key-with-at-least-32-characters-1234",
        SMTP_ENABLED=False,
        PRIVATE_UPLOAD_DIR=str(tmp_path / "private_uploads"),
    )
    auth_repo = AuthRepository(fake_db)  # type: ignore[arg-type]
    dash_repo = FakeDashboardRepository(fake_db)
    exp_repo = FakeExpenseRepository(fake_db)
    storage = PrivateStorageService(
        base_dir=settings.PRIVATE_UPLOAD_DIR,
        max_size_bytes=settings.MAX_ATTACHMENT_SIZE_BYTES,
    )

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
        app.dependency_overrides[get_expense_repository] = lambda: exp_repo
        app.dependency_overrides[get_storage_service] = lambda: storage
        with TestClient(app) as test_client:
            yield test_client


def _register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Expense User",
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


def test_expense_crud_balance_and_cross_user_isolation(client: TestClient) -> None:
    csrf_a = _register_and_login(client, "exp_a@example.com")
    cats = client.get("/api/v1/expenses/categories").json()["data"]["categories"]
    accts = client.get("/api/v1/expenses/accounts").json()["data"]["accounts"]
    assert len(cats) == 25
    groceries_id = next(c["id"] for c in cats if c["name"] == "Groceries")
    acct_id = accts[0]["id"]

    # Create $120.00 expense (opening balance $1,000.00 -> $880.00)
    res = client.post(
        "/api/v1/expenses",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Weekly Groceries",
            "amount_minor": 12_000,
            "category_id": groceries_id,
            "account_id": acct_id,
            "payment_method": "debit_card",
            "merchant": "Trader Joe's",
            "occurred_at": datetime.now(UTC).isoformat(),
            "tags": ["food", "weekly"],
        },
    )
    assert res.status_code == 201
    expense_id = res.json()["data"]["expense"]["id"]
    assert (
        client.get("/api/v1/dashboard/summary").json()["data"]["total_balance"]["current_minor"]
        == 88_000
    )

    # Edit to $150.00 -> balance $850.00 (no double deduction!)
    upd = client.patch(
        f"/api/v1/expenses/{expense_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"amount_minor": 15_000},
    )
    assert upd.status_code == 200
    assert (
        client.get("/api/v1/dashboard/summary").json()["data"]["total_balance"]["current_minor"]
        == 85_000
    )

    # Cross-user isolation
    csrf_b = _register_and_login(client, "exp_b@example.com")
    assert client.get(f"/api/v1/expenses/{expense_id}").status_code == 404
    assert (
        client.delete(
            f"/api/v1/expenses/{expense_id}", headers={"X-CSRF-Token": csrf_b}
        ).status_code
        == 404
    )

    # User A deletes -> balance reverts to $1,000.00
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "exp_a@example.com", "password": "StrongPass1!"},
    )
    csrf_a2 = str(login_a.cookies.get("csrf_token"))
    assert (
        client.delete(
            f"/api/v1/expenses/{expense_id}", headers={"X-CSRF-Token": csrf_a2}
        ).status_code
        == 200
    )
    assert (
        client.get("/api/v1/dashboard/summary").json()["data"]["total_balance"]["current_minor"]
        == 100_000
    )


def test_receipt_upload_malicious_signature_and_access_control(client: TestClient) -> None:
    csrf_a = _register_and_login(client, "rec_a@example.com")
    cats = client.get("/api/v1/expenses/categories").json()["data"]["categories"]
    accts = client.get("/api/v1/expenses/accounts").json()["data"]["accounts"]
    exp_res = client.post(
        "/api/v1/expenses",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "title": "Coffee",
            "amount_minor": 500,
            "category_id": cats[0]["id"],
            "account_id": accts[0]["id"],
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    expense_id = exp_res.json()["data"]["expense"]["id"]

    # Malicious disguised file (.jpg extension with HTML/script bytes) -> rejected
    bad_upload = client.post(
        f"/api/v1/expenses/{expense_id}/attachments",
        headers={"X-CSRF-Token": csrf_a},
        files={"file": ("evil.jpg", b"<script>alert(1)</script>", "image/jpeg")},
    )
    assert bad_upload.status_code == 400
    assert bad_upload.json()["error"]["code"] == "INVALID_FILE_SIGNATURE"

    # Valid PNG signature upload -> accepted
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    ok_upload = client.post(
        f"/api/v1/expenses/{expense_id}/attachments",
        headers={"X-CSRF-Token": csrf_a},
        files={"file": ("receipt.png", valid_png, "image/png")},
    )
    assert ok_upload.status_code == 201
    att_id = ok_upload.json()["data"]["attachment"]["attachment_id"]

    # Owner download works
    dl = client.get(f"/api/v1/expenses/{expense_id}/attachments/{att_id}/download")
    assert dl.status_code == 200
    assert dl.content == valid_png

    # Cross-user attachment download blocked
    _register_and_login(client, "rec_b@example.com")
    assert (
        client.get(f"/api/v1/expenses/{expense_id}/attachments/{att_id}/download").status_code
        == 404
    )


@pytest.mark.asyncio
async def test_recurring_expense_scheduled_vs_paid_lifecycle(
    fake_db: InMemoryDatabase, tmp_path: Path
) -> None:
    repo = FakeExpenseRepository(fake_db)
    storage = PrivateStorageService(str(tmp_path / "up"), 5 * 1024 * 1024)
    service = ExpenseService(repo, storage)  # type: ignore[arg-type]
    dash_repo = FakeDashboardRepository(fake_db)
    uid = ObjectId()

    await repo.ensure_default_expense_categories(uid)
    await repo.ensure_default_account(uid, "USD")
    cats = await repo.list_expense_categories(uid)
    accts = await repo.list_active_accounts(uid)

    from app.schemas.expense import RecurringExpenseCreate
    from app.utils.recurrence import RecurringFrequency

    rule = await service.create_recurring(
        user_id=uid,
        payload=RecurringExpenseCreate(
            title="Monthly Rent",
            amount_minor=80_000,  # $800.00
            category_id=str(cats[0]["_id"]),
            account_id=str(accts[0]["_id"]),
            frequency=RecurringFrequency.MONTHLY,
            start_date=datetime.now(UTC) - timedelta(minutes=2),
            auto_pay=False,
        ),
    )

    # Concurrent scheduler run creates 1 'due' occurrence, 0 posted transactions!
    (d1, p1), (d2, p2) = await asyncio.gather(
        service.process_due_recurring_expenses(),
        service.process_due_recurring_expenses(),
    )
    assert d1 + d2 == 1
    assert p1 + p2 == 0
    assert len(fake_db["transactions"].docs) == 0
    # Account balance MUST remain $1,000.00 while occurrence is only 'due'
    assert await dash_repo.aggregate_net_balance_minor(user_id=uid, currency="USD") == 100_000

    # User explicitly pays the due occurrence -> creates 1 posted transaction & deducts $800.00
    rules = await service.list_recurring(user_id=uid)
    occ_id = rules[0].due_occurrences[0].id
    await service.pay_due_occurrence(user_id=uid, recurring_id=rule.id, occurrence_id=occ_id)
    assert len(fake_db["transactions"].docs) == 1
    assert await dash_repo.aggregate_net_balance_minor(user_id=uid, currency="USD") == 20_000
