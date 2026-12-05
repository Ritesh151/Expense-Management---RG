import asyncio
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import get_auth_repository, get_recurring_repository
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.recurring_repository import RecurringRepository
from app.services.recurring_service import RecurringService
from app.utils.recurrence import RecurringFrequency, compute_next_occurrence_utc
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase


class FakeRecurringRepository(RecurringRepository):
    """In-memory RecurringRepository with atomic claim and idempotent slot checks."""

    def __init__(self, db: InMemoryDatabase) -> None:
        super().__init__(db)  # type: ignore[arg-type]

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

    async def claim_due_rule(
        self, *, now_utc: datetime, lock_seconds: int = 120
    ) -> dict[str, Any] | None:
        due = []
        for r in self._rules.docs:
            if r.get("is_deleted") or r.get("status") != "active":
                continue
            nxt = r["next_occurrence"]
            if nxt.tzinfo is None:
                nxt = nxt.replace(tzinfo=UTC)
            if nxt > now_utc:
                continue
            lock = r.get("processing_lock_until")
            if lock is not None:
                if lock.tzinfo is None:
                    lock = lock.replace(tzinfo=UTC)
                if lock >= now_utc:
                    continue
            due.append(r)
        if not due:
            return None
        due.sort(key=lambda d: d["next_occurrence"])
        chosen = due[0]
        chosen["processing_lock_until"] = now_utc + timedelta(seconds=lock_seconds)
        return chosen

    async def release_rule_claim(self, *, recurring_id: ObjectId, updates: dict[str, Any]) -> None:
        for r in self._rules.docs:
            if r["_id"] == recurring_id:
                r.update(updates)
                r["processing_lock_until"] = None
                break

    async def upsert_occurrence_idempotent(
        self, doc: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]:
        for o in self._occurrences.docs:
            if (
                o["recurring_id"] == doc["recurring_id"]
                and o["scheduled_for_utc"] == doc["scheduled_for_utc"]
            ):
                return o, False
        doc["_id"] = ObjectId()
        self._occurrences.docs.append(doc)
        return doc, True

    async def insert_transaction_idempotent(self, tx_doc: dict[str, Any]) -> tuple[ObjectId, bool]:
        for t in self._transactions.docs:
            if (
                not t.get("is_deleted", False)
                and t.get("recurring_source_id") == tx_doc["recurring_source_id"]
                and t.get("scheduled_for_utc") == tx_doc["scheduled_for_utc"]
            ):
                return t["_id"], False
        tx_doc["_id"] = ObjectId()
        self._transactions.docs.append(tx_doc)
        return tx_doc["_id"], True

    async def record_job_execution(self, job_doc: dict[str, Any]) -> None:
        for j in self._jobs.docs:
            if (
                j["recurring_id"] == job_doc["recurring_id"]
                and j["scheduled_for_utc"] == job_doc["scheduled_for_utc"]
            ):
                j.update(job_doc)
                return
        job_doc["_id"] = ObjectId()
        self._jobs.docs.append(job_doc)

    async def create_notification_if_new(self, doc: dict[str, Any]) -> bool:
        for n in self._notifications.docs:
            if (
                n["user_id"] == doc["user_id"]
                and n["recurring_id"] == doc["recurring_id"]
                and n["scheduled_for_utc"] == doc["scheduled_for_utc"]
                and n["event_type"] == doc["event_type"]
            ):
                return False
        doc["_id"] = ObjectId()
        self._notifications.docs.append(doc)
        return True


@pytest.fixture()
def recurring_client() -> Generator[tuple[TestClient, InMemoryDatabase], None, None]:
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
    app.dependency_overrides[get_recurring_repository] = lambda: FakeRecurringRepository(db)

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
            "full_name": "Recurring User",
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


def test_recurrence_month_end_leap_year_and_frequencies() -> None:
    jan31 = datetime(2026, 1, 31, 9, 0, tzinfo=UTC)
    feb = compute_next_occurrence_utc(
        current_utc=jan31, frequency=RecurringFrequency.MONTHLY, day_of_month=31
    )
    assert feb.date() == date(2026, 2, 28)
    mar = compute_next_occurrence_utc(
        current_utc=feb, frequency=RecurringFrequency.MONTHLY, day_of_month=31
    )
    assert mar.date() == date(2026, 3, 31)

    leap = datetime(2024, 2, 29, 9, 0, tzinfo=UTC)
    next_yr = compute_next_occurrence_utc(current_utc=leap, frequency=RecurringFrequency.YEARLY)
    assert next_yr.date() == date(2025, 2, 28)

    biweekly = compute_next_occurrence_utc(current_utc=jan31, frequency=RecurringFrequency.BIWEEKLY)
    assert biweekly.date() == date(2026, 2, 14)


def test_automation_modes_idempotency_concurrency_pause_skip_and_forecast(
    recurring_client: tuple[TestClient, InMemoryDatabase],
) -> None:
    client, db = recurring_client
    u1_str, csrf1 = _register_and_login(client, "rec-owner@example.com")
    u1 = ObjectId(u1_str)

    cat_exp = ObjectId()
    cat_inc = ObjectId()
    acct_bank = ObjectId()
    db["categories"].docs.extend(
        [
            {
                "_id": cat_exp,
                "user_id": u1,
                "name": "Rent",
                "type": "expense",
                "is_deleted": False,
            },
            {
                "_id": cat_inc,
                "user_id": u1,
                "name": "Salary",
                "type": "income",
                "is_deleted": False,
            },
        ]
    )
    db["accounts"].docs.append(
        {
            "_id": acct_bank,
            "user_id": u1,
            "name": "Main Bank",
            "currency": "USD",
            "is_deleted": False,
        }
    )

    past_start = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
    future_start = (datetime.now(UTC) + timedelta(days=5)).date().isoformat()

    # 1. Reminder-only rule (must NOT create transaction)
    r_rem = client.post(
        "/api/v1/recurring",
        headers=csrf1,
        json={
            "title": "Utility Reminder",
            "type": "expense",
            "amount_minor": 5000,
            "currency": "USD",
            "category_id": str(cat_exp),
            "account_id": str(acct_bank),
            "frequency": "monthly",
            "start_date": past_start,
            "automation_mode": "reminder_only",
        },
    )
    assert r_rem.status_code == 201

    # 2. Scheduled draft rule (creates status='pending' transaction)
    r_draft = client.post(
        "/api/v1/recurring",
        headers=csrf1,
        json={
            "title": "Internet Draft",
            "type": "expense",
            "amount_minor": 6000,
            "currency": "USD",
            "category_id": str(cat_exp),
            "account_id": str(acct_bank),
            "frequency": "monthly",
            "start_date": past_start,
            "automation_mode": "scheduled_draft",
        },
    )
    assert r_draft.status_code == 201

    # 3. Auto-post rule (creates status='posted' transaction)
    r_auto = client.post(
        "/api/v1/recurring",
        headers=csrf1,
        json={
            "title": "Paycheck Auto",
            "type": "income",
            "amount_minor": 300000,
            "currency": "USD",
            "category_id": str(cat_inc),
            "account_id": str(acct_bank),
            "frequency": "biweekly",
            "start_date": past_start,
            "automation_mode": "auto_post",
        },
    )
    assert r_auto.status_code == 201
    auto_id = r_auto.json()["data"]["rule"]["id"]

    # Run two concurrent worker passes -> only 3 occurrences processed, zero duplicates!
    service = RecurringService(FakeRecurringRepository(db))

    async def _run_concurrent() -> list[dict[str, int]]:
        return await asyncio.gather(
            service.process_due_automations(now_utc=datetime.now(UTC)),
            service.process_due_automations(now_utc=datetime.now(UTC)),
        )

    results = asyncio.run(_run_concurrent())
    total_processed = sum(r["processed"] for r in results)
    assert total_processed == 3
    assert len(db["transactions"].docs) == 2
    statuses = sorted(t["status"] for t in db["transactions"].docs)
    assert statuses == ["pending", "posted"]

    # Pause, resume, skip-next, and forecast
    assert client.post(f"/api/v1/recurring/{auto_id}/pause", headers=csrf1).status_code == 200
    fc_paused = client.get("/api/v1/recurring/forecast?horizon_days=30").json()["data"]
    assert fc_paused["expected_income_minor"] == 0

    assert client.post(f"/api/v1/recurring/{auto_id}/resume", headers=csrf1).status_code == 200
    assert client.post(f"/api/v1/recurring/{auto_id}/skip-next", headers=csrf1).status_code == 200

    # Calendar & history
    cal = client.get(f"/api/v1/recurring/calendar?start_date={past_start}&end_date={future_start}")
    assert cal.status_code == 200
    assert len(cal.json()["data"]["items"]) >= 3

    hist = client.get(f"/api/v1/recurring/{auto_id}/history")
    assert hist.status_code == 200
    assert len(hist.json()["data"]["history"]) >= 1

    # Cross-user isolation
    _register_and_login(client, "rec-other@example.com")
    assert client.get(f"/api/v1/recurring/{auto_id}").status_code == 404
