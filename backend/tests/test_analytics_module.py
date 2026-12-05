from collections import defaultdict
from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
from app.api.dependencies import (
    get_account_repository,
    get_analytics_repository,
    get_auth_repository,
    get_budget_repository,
)
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.account_repository import AccountRepository
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.auth_repository import AuthRepository
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase
from tests.test_budgets_module import FakeBudgetRepository


class FakeAccountRepositoryForAnalytics(AccountRepository):
    def __init__(self, db: InMemoryDatabase) -> None:
        super().__init__(db)  # type: ignore[arg-type]

    async def aggregate_account_flows(self, user_id: ObjectId) -> dict[ObjectId, tuple[int, int]]:
        flows: dict[ObjectId, list[int]] = defaultdict(lambda: [0, 0])
        for tx in self._db["transactions"].docs:
            if (
                tx.get("user_id") != user_id
                or tx.get("is_deleted", False)
                or tx.get("status") != "posted"
            ):
                continue
            aid = tx.get("account_id")
            if aid is None:
                continue
            amt = int(tx["amount_minor"])
            if tx.get("type") == "income" or (
                tx.get("type") == "transfer" and tx.get("transfer_direction") == "in"
            ):
                flows[aid][0] += amt
            elif tx.get("type") == "expense" or (
                tx.get("type") == "transfer" and tx.get("transfer_direction") == "out"
            ):
                flows[aid][1] += amt
        return {aid: (vals[0], vals[1]) for aid, vals in flows.items()}


class FakeAnalyticsRepository(AnalyticsRepository):
    def __init__(self, db: InMemoryDatabase) -> None:
        super().__init__(db)  # type: ignore[arg-type]

    async def list_distinct_currencies(self, user_id: ObjectId) -> list[str]:
        return sorted(
            {
                str(t.get("currency", "USD")).upper()
                for t in self._transactions.docs
                if t.get("user_id") == user_id
                and not t.get("is_deleted", False)
                and t.get("status") == "posted"
            }
        )

    def _eligible(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        category_id: ObjectId | None = None,
        account_id: ObjectId | None = None,
    ) -> list[dict[str, Any]]:
        res = []
        for t in self._transactions.docs:
            if (
                t.get("user_id") != user_id
                or t.get("is_deleted", False)
                or t.get("status") != "posted"
                or str(t.get("currency", "")).upper() != currency
            ):
                continue
            occ: datetime = t["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            if not (start_utc <= occ < end_utc):
                continue
            if category_id is not None and t.get("category_id") != category_id:
                continue
            if account_id is not None and t.get("account_id") != account_id:
                continue
            res.append(t)
        return res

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
        rows = self._eligible(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_id=category_id,
            account_id=account_id,
        )
        inc = 0
        exp = 0
        ref = 0
        cnt = 0
        for t in rows:
            if t.get("type") == "income":
                cnt += 1
                if t.get("is_refund"):
                    ref += int(t["amount_minor"])
                else:
                    inc += int(t["amount_minor"])
            elif t.get("type") == "expense":
                cnt += 1
                exp += int(t["amount_minor"])
        return {"income_minor": inc, "expense_minor": max(0, exp - ref), "tx_count": cnt}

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
        rows = self._eligible(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            category_id=category_id,
            account_id=account_id,
        )
        tz = ZoneInfo(tz_name)
        buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"income_minor": 0, "gross_expense_minor": 0, "refund_minor": 0, "tx_count": 0}
        )
        for t in rows:
            if t.get("type") not in {"income", "expense"}:
                continue
            occ = t["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            key = occ.astimezone(tz).strftime(date_format)
            buckets[key]["tx_count"] += 1
            if t.get("type") == "income":
                if t.get("is_refund"):
                    buckets[key]["refund_minor"] += int(t["amount_minor"])
                else:
                    buckets[key]["income_minor"] += int(t["amount_minor"])
            else:
                buckets[key]["gross_expense_minor"] += int(t["amount_minor"])
        return [{"_id": k, **v} for k, v in sorted(buckets.items())]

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
        rows = self._eligible(
            user_id=user_id,
            currency=currency,
            start_utc=start_utc,
            end_utc=end_utc,
            account_id=account_id,
        )
        cats: dict[ObjectId | None, dict[str, int]] = defaultdict(
            lambda: {"gross": 0, "refund": 0, "tx_count": 0}
        )
        for t in rows:
            cid = t.get("category_id")
            if kind == "income":
                if t.get("type") == "income" and not t.get("is_refund"):
                    cats[cid]["gross"] += int(t["amount_minor"])
                    cats[cid]["tx_count"] += 1
            else:
                if t.get("type") == "expense":
                    cats[cid]["gross"] += int(t["amount_minor"])
                    cats[cid]["tx_count"] += 1
                elif t.get("type") == "income" and t.get("is_refund"):
                    cats[cid]["refund"] += int(t["amount_minor"])
                    cats[cid]["tx_count"] += 1
        return [{"_id": k, **v} for k, v in cats.items()]

    async def aggregate_by_account(
        self,
        *,
        user_id: ObjectId,
        start_utc: datetime,
        end_utc: datetime,
        currency: str | None = None,
    ) -> tuple[list[dict[str, Any]], dict[ObjectId, dict[str, int]]]:
        accts = [
            a
            for a in self._accounts.docs
            if a.get("user_id") == user_id
            and not a.get("is_deleted", False)
            and (not currency or a.get("currency") == currency.upper())
        ]
        flows: dict[ObjectId, dict[str, int]] = defaultdict(
            lambda: {"credits": 0, "debits": 0, "tx_count": 0}
        )
        for t in self._transactions.docs:
            if (
                t.get("user_id") != user_id
                or t.get("is_deleted", False)
                or t.get("status") != "posted"
            ):
                continue
            occ = t["occurred_at"]
            if occ.tzinfo is None:
                occ = occ.replace(tzinfo=UTC)
            if not (start_utc <= occ < end_utc):
                continue
            aid = t.get("account_id")
            if aid is None:
                continue
            flows[aid]["tx_count"] += 1
            if t.get("type") == "income" or (
                t.get("type") == "transfer" and t.get("transfer_direction") == "in"
            ):
                flows[aid]["credits"] += int(t["amount_minor"])
            elif t.get("type") == "expense" or (
                t.get("type") == "transfer" and t.get("transfer_direction") == "out"
            ):
                flows[aid]["debits"] += int(t["amount_minor"])
        return accts, dict(flows)

    async def aggregate_expense_payment_methods(
        self, *, user_id: ObjectId, currency: str, start_utc: datetime, end_utc: datetime
    ) -> list[dict[str, Any]]:
        rows = self._eligible(
            user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
        )
        pm: dict[str, dict[str, int]] = defaultdict(lambda: {"amount_minor": 0, "tx_count": 0})
        for t in rows:
            if t.get("type") == "expense":
                k = str(t.get("payment_method") or "unspecified")
                pm[k]["amount_minor"] += int(t["amount_minor"])
                pm[k]["tx_count"] += 1
        return [{"_id": k, **v} for k, v in pm.items()]

    async def aggregate_expense_merchants(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        rows = self._eligible(
            user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
        )
        m: dict[str, dict[str, int]] = defaultdict(lambda: {"amount_minor": 0, "tx_count": 0})
        for t in rows:
            if t.get("type") == "expense" and t.get("merchant"):
                k = str(t["merchant"])
                m[k]["amount_minor"] += int(t["amount_minor"])
                m[k]["tx_count"] += 1
        return sorted(
            [{"_id": k, **v} for k, v in m.items()],
            key=lambda x: x["amount_minor"],
            reverse=True,
        )[:limit]

    async def list_largest_expenses(
        self,
        *,
        user_id: ObjectId,
        currency: str,
        start_utc: datetime,
        end_utc: datetime,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        rows = [
            t
            for t in self._eligible(
                user_id=user_id, currency=currency, start_utc=start_utc, end_utc=end_utc
            )
            if t.get("type") == "expense"
        ]
        rows.sort(key=lambda t: int(t["amount_minor"]), reverse=True)
        return rows[:limit]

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
        rows = [
            t
            for t in self._eligible(
                user_id=user_id,
                currency=currency,
                start_utc=start_utc,
                end_utc=end_utc,
                category_id=category_id,
                account_id=account_id,
            )
            if t.get("type") in tx_types
        ]
        rows.sort(key=lambda t: t["occurred_at"], reverse=True)
        skip = (page - 1) * page_size
        return rows[skip : skip + page_size], len(rows)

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


@pytest.fixture()
def analytics_client() -> Generator[tuple[TestClient, InMemoryDatabase], None, None]:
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
    app.dependency_overrides[get_analytics_repository] = lambda: FakeAnalyticsRepository(db)
    app.dependency_overrides[get_account_repository] = lambda: FakeAccountRepositoryForAnalytics(db)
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


def _register_and_login(client: TestClient, email: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "full_name": "Analytics User",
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
    return str(user_id)


def test_analytics_overview_cash_flow_savings_zero_income_and_reports(
    analytics_client: tuple[TestClient, InMemoryDatabase],
) -> None:
    client, db = analytics_client
    u1_str = _register_and_login(client, "analytics-owner@example.com")
    u1 = ObjectId(u1_str)
    now = datetime.now(UTC)

    acct_bank = ObjectId()
    acct_card = ObjectId()
    cat_salary = ObjectId()
    cat_food = ObjectId()

    db["accounts"].docs.extend(
        [
            {
                "_id": acct_bank,
                "user_id": u1,
                "name": "Checking",
                "account_type": "bank",
                "currency": "USD",
                "opening_balance_minor": 100000,
                "include_in_net_worth": True,
                "is_archived": False,
                "is_deleted": False,
                "created_at": now,
                "updated_at": now,
            },
            {
                "_id": acct_card,
                "user_id": u1,
                "name": "Credit Card",
                "account_type": "credit_card",
                "currency": "USD",
                "opening_balance_minor": 0,
                "credit_limit_minor": 500000,
                "include_in_net_worth": True,
                "is_archived": False,
                "is_deleted": False,
                "created_at": now,
                "updated_at": now,
            },
        ]
    )
    db["categories"].docs.extend(
        [
            {"_id": cat_salary, "user_id": u1, "name": "Salary", "color": "#2F5D50"},
            {"_id": cat_food, "user_id": u1, "name": "Food", "color": "#577A62"},
        ]
    )

    # This month: $4,000 income, $1,200 expense - $200 refund = $1,000 net expense
    # + $500 transfer (excluded from income/expense!)
    # Net savings = $3,000 (75% savings rate)
    db["transactions"].docs.extend(
        [
            {
                "_id": ObjectId(),
                "user_id": u1,
                "type": "income",
                "status": "posted",
                "is_deleted": False,
                "currency": "USD",
                "amount_minor": 400000,
                "category_id": cat_salary,
                "account_id": acct_bank,
                "title": "Payroll",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": u1,
                "type": "expense",
                "status": "posted",
                "is_deleted": False,
                "currency": "USD",
                "amount_minor": 120000,
                "category_id": cat_food,
                "account_id": acct_card,
                "merchant": "Whole Foods",
                "payment_method": "card",
                "title": "Groceries",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": u1,
                "type": "income",
                "is_refund": True,
                "status": "posted",
                "is_deleted": False,
                "currency": "USD",
                "amount_minor": 20000,
                "category_id": cat_food,
                "account_id": acct_card,
                "title": "Grocery Refund",
                "occurred_at": now,
            },
            {
                "_id": ObjectId(),
                "user_id": u1,
                "type": "transfer",
                "transfer_direction": "out",
                "status": "posted",
                "is_deleted": False,
                "currency": "USD",
                "amount_minor": 50000,
                "account_id": acct_bank,
                "title": "Card Payment",
                "occurred_at": now,
            },
        ]
    )

    ov = client.get("/api/v1/analytics/overview?preset=this_month").json()["data"]
    assert ov["total_income_minor"] == 400000
    assert ov["total_expenses_minor"] == 100000
    assert ov["net_savings_minor"] == 300000
    assert ov["savings_rate_pct"] == 75.0
    assert ov["total_liabilities_minor"] == 100000

    cf = client.get("/api/v1/analytics/cash-flow?preset=this_month").json()["data"]
    assert cf["net_cash_flow_minor"] == 300000

    # Zero-income period (last_month) handles savings_rate_pct safely as None
    sav_last = client.get("/api/v1/analytics/savings?preset=last_month").json()["data"]
    assert sav_last["savings_rate_pct"] is None

    # Reports endpoint
    rep = client.get("/api/v1/reports?report_type=category&preset=this_month").json()["data"]
    assert rep["total_primary_minor"] == 100000
    assert len(rep["rows"]) == 1

    # Cross-user isolation
    _register_and_login(client, "analytics-other@example.com")
    ov_other = client.get("/api/v1/analytics/overview?preset=this_month").json()["data"]
    assert ov_other["total_income_minor"] == 0
    assert ov_other["total_expenses_minor"] == 0
