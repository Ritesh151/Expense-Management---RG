from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import get_auth_repository, get_dashboard_repository
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.services.dashboard_service import DashboardService
from app.utils.date_ranges import DatePeriodPreset, resolve_date_window
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase


class FakeDashboardRepository:
    """
    Deterministic in-memory implementation of DashboardRepository aggregation
    contracts for verifying financial math, timezone windows, and user isolation.
    """

    def __init__(self, db: InMemoryDatabase) -> None:
        self._db = db

    async def get_user_preferences(self, user_id: ObjectId) -> dict[str, Any]:
        doc = await self._db["user_settings"].find_one({"user_id": user_id})
        if doc is None:
            return {"default_currency": "USD", "timezone": "UTC", "week_starts_on": "monday"}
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
        accounts = [
            a
            for a in self._db["accounts"].docs
            if a["user_id"] == user_id
            and not a.get("is_deleted", False)
            and not a.get("is_archived", False)
            and a.get("include_in_net_worth", True)
            and a.get("currency") == currency
        ]
        if not accounts:
            return 0
        acct_ids = {a["_id"] for a in accounts}
        opening = sum(int(a.get("opening_balance_minor", 0)) for a in accounts)
        credits = 0
        debits = 0
        for tx in self._db["transactions"].docs:
            if (
                tx["user_id"] != user_id
                or tx.get("is_deleted", False)
                or tx.get("status", "posted") != "posted"
                or tx.get("currency") != currency
                or tx.get("account_id") not in acct_ids
            ):
                continue
            if as_of_utc is not None and tx["occurred_at"] >= as_of_utc:
                continue
            if tx["type"] == "income" or (
                tx["type"] == "transfer" and tx.get("transfer_direction") == "in"
            ):
                credits += int(tx["amount_minor"])
            elif tx["type"] == "expense" or (
                tx["type"] == "transfer" and tx.get("transfer_direction") == "out"
            ):
                debits += int(tx["amount_minor"])
        return opening + credits - debits

    def _eligible_period_txs(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> list[dict[str, Any]]:
        return [
            tx
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and not tx.get("is_deleted", False)
            and tx.get("status", "posted") == "posted"
            and tx.get("currency") == currency
            and start_utc <= tx["occurred_at"] < end_utc
        ]

    async def aggregate_period_totals(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> dict[str, int]:
        gross_income = 0
        refunds = 0
        gross_expenses = 0
        for tx in self._eligible_period_txs(
            user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
        ):
            if tx["type"] == "income":
                if tx.get("is_refund", False):
                    refunds += int(tx["amount_minor"])
                else:
                    gross_income += int(tx["amount_minor"])
            elif tx["type"] == "expense":
                gross_expenses += int(tx["amount_minor"])
        return {
            "gross_income_minor": gross_income,
            "refund_minor": refunds,
            "gross_expense_minor": gross_expenses,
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
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(timezone_name)
        buckets: dict[str, dict[str, int]] = {}
        for tx in self._eligible_period_txs(
            user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
        ):
            if tx["type"] not in ("income", "expense"):
                continue
            local_dt = tx["occurred_at"].astimezone(tz)
            key = local_dt.strftime(date_format)
            b = buckets.setdefault(
                key, {"gross_income_minor": 0, "refund_minor": 0, "gross_expense_minor": 0}
            )
            if tx["type"] == "income":
                if tx.get("is_refund", False):
                    b["refund_minor"] += int(tx["amount_minor"])
                else:
                    b["gross_income_minor"] += int(tx["amount_minor"])
            else:
                b["gross_expense_minor"] += int(tx["amount_minor"])
        return [{"_id": k, **v} for k, v in sorted(buckets.items())]

    async def aggregate_category_breakdown(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
    ) -> list[dict[str, Any]]:
        grouped: dict[ObjectId | None, dict[str, int]] = {}
        for tx in self._eligible_period_txs(
            user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
        ):
            if tx["type"] == "expense" or (tx["type"] == "income" and tx.get("is_refund", False)):
                cat_id = tx.get("category_id")
                g = grouped.setdefault(cat_id, {"gross_expense_minor": 0, "refund_minor": 0})
                if tx["type"] == "expense":
                    g["gross_expense_minor"] += int(tx["amount_minor"])
                else:
                    g["refund_minor"] += int(tx["amount_minor"])

        rows: list[dict[str, Any]] = []
        for cat_id, vals in grouped.items():
            cat_docs = [c for c in self._db["categories"].docs if c["_id"] == cat_id]
            rows.append({"_id": cat_id, "category": cat_docs, **vals})
        return rows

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
        rows = [
            tx
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and not tx.get("is_deleted", False)
            and start_utc <= tx["occurred_at"] < end_utc
            and (currency is None or tx.get("currency") == currency)
        ]
        rows.sort(key=lambda r: r["occurred_at"], reverse=sort_order < 0)
        total = len(rows)
        start = (page - 1) * page_size
        sliced = rows[start : start + page_size]
        enriched: list[dict[str, Any]] = []
        for tx in sliced:
            cat_docs = [c for c in self._db["categories"].docs if c["_id"] == tx.get("category_id")]
            acct_docs = [a for a in self._db["accounts"].docs if a["_id"] == tx.get("account_id")]
            enriched.append({**tx, "category_doc": cat_docs, "account_doc": acct_docs})
        return enriched, total

    async def get_budget_overview_rows(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        target_month: str,
        month_start_utc: datetime,
        month_end_utc: datetime,
    ) -> tuple[list[dict[str, Any]], dict[ObjectId | None, int], dict[ObjectId, str]]:
        budgets = [
            b
            for b in self._db["budgets"].docs
            if b["user_id"] == user_id
            and not b.get("is_deleted", False)
            and b.get("month") == target_month
            and b.get("currency") == currency
        ]
        if not budgets:
            return [], {}, {}

        cat_names = {
            c["_id"]: str(c["name"]) for c in self._db["categories"].docs if c["user_id"] == user_id
        }
        spent_by_cat: dict[ObjectId | None, int] = {}
        total_all = 0
        for tx in self._eligible_period_txs(
            user_id=user_id,
            currency=currency,
            start_utc=month_start_utc,
            end_utc=month_end_utc,
        ):
            if tx["type"] == "expense":
                cid = tx.get("category_id")
                spent_by_cat[cid] = spent_by_cat.get(cid, 0) + int(tx["amount_minor"])
                total_all += int(tx["amount_minor"])
            elif tx["type"] == "income" and tx.get("is_refund", False):
                cid = tx.get("category_id")
                spent_by_cat[cid] = max(0, spent_by_cat.get(cid, 0) - int(tx["amount_minor"]))
                total_all = max(0, total_all - int(tx["amount_minor"]))
        spent_by_cat[None] = total_all
        return budgets, spent_by_cat, cat_names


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
        with TestClient(app) as test_client:
            yield test_client


def _signup_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
            "terms_accepted": True,
        },
    )
    client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass1!"},
    )
    me = client.get("/api/v1/users/me").json()["data"]["user"]
    return str(me["id"])


def test_dashboard_requires_authentication(client: TestClient) -> None:
    for path in (
        "/api/v1/dashboard/summary",
        "/api/v1/dashboard/cash-flow",
        "/api/v1/dashboard/income-expenses",
        "/api/v1/dashboard/spending-trends",
        "/api/v1/dashboard/category-breakdown",
        "/api/v1/dashboard/recent-transactions",
        "/api/v1/dashboard/budget-overview",
    ):
        assert client.get(path).status_code == 401


def test_zero_transactions_and_private_cache_headers(client: TestClient) -> None:
    _signup_and_login(client, "empty@example.com")
    res = client.get("/api/v1/dashboard/summary?period=this_month")
    assert res.status_code == 200
    assert "no-store" in res.headers.get("Cache-Control", "")
    data = res.json()["data"]
    assert data["total_balance"]["current_minor"] == 0
    assert data["total_income"]["current_minor"] == 0
    assert data["total_expenses"]["current_minor"] == 0
    assert data["net_savings"]["current_minor"] == 0
    assert data["savings_rate_percent"] == 0.0
    assert data["health_status"] == "no_activity"

    budgets = client.get("/api/v1/dashboard/budget-overview").json()["data"]
    assert budgets["items"] == []


@pytest.mark.asyncio
async def test_financial_scenarios_accounts_transfers_refunds_reversals(
    fake_db: InMemoryDatabase,
) -> None:
    uid = ObjectId()
    other_uid = ObjectId()
    checking = ObjectId()
    savings = ObjectId()
    groceries = ObjectId()
    salary = ObjectId()

    # Multiple accounts with opening balances
    fake_db["accounts"].docs.extend(
        [
            {
                "_id": checking,
                "user_id": uid,
                "name": "Checking",
                "currency": "USD",
                "opening_balance_minor": 100_000,  # $1,000.00
                "include_in_net_worth": True,
                "is_deleted": False,
                "is_archived": False,
            },
            {
                "_id": savings,
                "user_id": uid,
                "name": "Savings",
                "currency": "USD",
                "opening_balance_minor": 200_000,  # $2,000.00
                "include_in_net_worth": True,
                "is_deleted": False,
                "is_archived": False,
            },
            # Cross-user account must be ignored
            {
                "_id": ObjectId(),
                "user_id": other_uid,
                "name": "Other User",
                "currency": "USD",
                "opening_balance_minor": 999_900,
                "include_in_net_worth": True,
                "is_deleted": False,
                "is_archived": False,
            },
        ]
    )
    fake_db["categories"].docs.extend(
        [
            {"_id": groceries, "user_id": uid, "name": "Groceries", "color": "#577A62"},
            {"_id": salary, "user_id": uid, "name": "Salary", "color": "#548466"},
        ]
    )

    now = datetime.now(UTC)
    fake_db["transactions"].docs.extend(
        [
            # Income: $5,000.00
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": checking,
                "category_id": salary,
                "type": "income",
                "status": "posted",
                "is_refund": False,
                "is_deleted": False,
                "amount_minor": 500_000,
                "currency": "USD",
                "title": "Salary",
                "occurred_at": now,
            },
            # Expense: $200.00
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": checking,
                "category_id": groceries,
                "type": "expense",
                "status": "posted",
                "is_refund": False,
                "is_deleted": False,
                "amount_minor": 20_000,
                "currency": "USD",
                "title": "Groceries",
                "occurred_at": now,
            },
            # Refund on Groceries: $50.00 (reduces net Groceries expense to $150.00)
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": checking,
                "category_id": groceries,
                "type": "income",
                "status": "posted",
                "is_refund": True,
                "is_deleted": False,
                "amount_minor": 5_000,
                "currency": "USD",
                "title": "Groceries Refund",
                "occurred_at": now,
            },
            # Internal transfer $300.00 out of checking -> into savings
            # (must not affect income/expense or net worth)
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": checking,
                "category_id": None,
                "type": "transfer",
                "transfer_direction": "out",
                "status": "posted",
                "is_deleted": False,
                "amount_minor": 30_000,
                "currency": "USD",
                "title": "Transfer to Savings",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": savings,
                "category_id": None,
                "type": "transfer",
                "transfer_direction": "in",
                "status": "posted",
                "is_deleted": False,
                "amount_minor": 30_000,
                "currency": "USD",
                "title": "Transfer from Checking",
                "occurred_at": now,
            },
            # Reversed expense: $900.00 (must be completely excluded)
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": checking,
                "category_id": groceries,
                "type": "expense",
                "status": "reversed",
                "is_deleted": False,
                "amount_minor": 90_000,
                "currency": "USD",
                "title": "Reversed Charge",
                "occurred_at": now,
            },
        ]
    )

    service = DashboardService(FakeDashboardRepository(fake_db))  # type: ignore[arg-type]
    summary = await service.get_summary(user_id=uid, period=DatePeriodPreset.THIS_MONTH)

    assert summary.total_income.current_minor == 500_000
    assert summary.total_expenses.current_minor == 15_000
    assert summary.net_savings.current_minor == 485_000
    assert summary.savings_rate_percent == 97.0
    # Opening $3,000 + $5,000 income - $200 expense + $50 refund + $0 net transfers = $7,850.00
    assert summary.total_balance.current_minor == 785_000

    breakdown = await service.get_category_breakdown(
        user_id=uid, period=DatePeriodPreset.THIS_MONTH
    )
    assert breakdown.total_expense_minor == 15_000
    assert len(breakdown.categories) == 1
    assert breakdown.categories[0].category_name == "Groceries"
    assert breakdown.categories[0].amount_minor == 15_000
    assert breakdown.categories[0].percentage == 100.0

    # Cross-user check: other_uid sees 0 income/expense
    other_summary = await service.get_summary(user_id=other_uid, period=DatePeriodPreset.THIS_MONTH)
    assert other_summary.total_income.current_minor == 0
    assert other_summary.total_balance.current_minor == 999_900


@pytest.mark.asyncio
async def test_negative_net_savings_and_zero_income_expenses_only(
    fake_db: InMemoryDatabase,
) -> None:
    uid = ObjectId()
    now = datetime.now(UTC)
    fake_db["transactions"].docs.append(
        {
            "_id": ObjectId(),
            "user_id": uid,
            "account_id": ObjectId(),
            "category_id": None,
            "type": "expense",
            "status": "posted",
            "is_deleted": False,
            "amount_minor": 25_000,
            "currency": "USD",
            "title": "Expense Only",
            "occurred_at": now,
        }
    )

    service = DashboardService(FakeDashboardRepository(fake_db))  # type: ignore[arg-type]
    summary = await service.get_summary(user_id=uid, period=DatePeriodPreset.THIS_MONTH)
    assert summary.total_income.current_minor == 0
    assert summary.total_expenses.current_minor == 25_000
    assert summary.net_savings.current_minor == -25_000
    assert summary.savings_rate_percent == 0.0
    assert summary.health_status == "deficit"


def test_timezone_and_month_year_boundaries() -> None:
    # 2026-12-01 00:30 IST (+05:30) == 2026-11-30 19:00 UTC
    ref_utc = datetime(2026, 12, 1, 0, 30, 0, tzinfo=UTC)

    ist_window = resolve_date_window(
        period=DatePeriodPreset.THIS_MONTH,
        timezone_name="Asia/Kolkata",
        now_utc=ref_utc,
    )
    utc_window = resolve_date_window(
        period=DatePeriodPreset.THIS_MONTH,
        timezone_name="UTC",
        now_utc=ref_utc,
    )

    # In IST, local date is 2026-12-01 (December); in UTC, local date is 2026-12-01 too,
    # while 2026-11-30 19:00 UTC is 2026-12-01 00:30 IST!
    nov_30_evening_utc = datetime(2026, 11, 30, 19, 0, 0, tzinfo=UTC)
    ist_dec = resolve_date_window(
        period=DatePeriodPreset.THIS_MONTH,
        timezone_name="Asia/Kolkata",
        now_utc=nov_30_evening_utc,
    )
    utc_nov = resolve_date_window(
        period=DatePeriodPreset.THIS_MONTH,
        timezone_name="UTC",
        now_utc=nov_30_evening_utc,
    )
    assert ist_dec.target_month == "2026-12"
    assert utc_nov.target_month == "2026-11"
    assert ist_window.local_start_date == date(2026, 12, 1)
    assert utc_window.local_start_date == date(2026, 12, 1)

    year_win = resolve_date_window(
        period=DatePeriodPreset.THIS_YEAR,
        timezone_name="UTC",
        now_utc=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
    )
    assert year_win.local_start_date == date(2026, 1, 1)
    assert year_win.local_end_date_inclusive == date(2026, 12, 31)
    assert year_win.prev_start_utc == datetime(2025, 1, 1, 0, 0, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_large_dataset_exact_integer_aggregation(fake_db: InMemoryDatabase) -> None:
    uid = ObjectId()
    acct = ObjectId()
    now = datetime.now(UTC)
    fake_db["accounts"].docs.append(
        {
            "_id": acct,
            "user_id": uid,
            "name": "Main",
            "currency": "USD",
            "opening_balance_minor": 0,
            "include_in_net_worth": True,
            "is_deleted": False,
            "is_archived": False,
        }
    )

    # 1,000 transactions of $0.10 (10 minor units) + 500 transactions of $0.20 (20 minor units)
    for idx in range(1000):
        fake_db["transactions"].docs.append(
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": acct,
                "category_id": None,
                "type": "income",
                "status": "posted",
                "is_refund": False,
                "is_deleted": False,
                "amount_minor": 10,
                "currency": "USD",
                "title": f"Micro Income {idx}",
                "occurred_at": now - timedelta(seconds=idx % 60),
            }
        )
    for idx in range(500):
        fake_db["transactions"].docs.append(
            {
                "_id": ObjectId(),
                "user_id": uid,
                "account_id": acct,
                "category_id": None,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "amount_minor": 20,
                "currency": "USD",
                "title": f"Micro Expense {idx}",
                "occurred_at": now - timedelta(seconds=idx % 60),
            }
        )

    service = DashboardService(FakeDashboardRepository(fake_db))  # type: ignore[arg-type]
    summary = await service.get_summary(user_id=uid, period=DatePeriodPreset.THIS_MONTH)
    assert summary.total_income.current_minor == 10_000  # Exact $100.00
    assert summary.total_expenses.current_minor == 10_000  # Exact $100.00
    assert summary.net_savings.current_minor == 0
    assert summary.total_balance.current_minor == 0
    assert summary.health_status == "balanced"


def test_invalid_custom_date_range_returns_400(client: TestClient) -> None:
    _signup_and_login(client, "dates@example.com")
    res = client.get(
        "/api/v1/dashboard/summary?period=custom&start_date=2026-12-10&end_date=2026-12-01"
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_DATE_RANGE"
