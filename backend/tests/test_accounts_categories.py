from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import (
    get_account_repository,
    get_auth_repository,
    get_category_repository,
    get_dashboard_repository,
    get_expense_repository,
    get_income_repository,
)
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.repositories.expense_repository import DEFAULT_EXPENSE_CATEGORIES
from app.repositories.income_repository import DEFAULT_INCOME_CATEGORIES
from bson import ObjectId
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase
from tests.test_dashboard_financials import FakeDashboardRepository
from tests.test_expense_module import FakeExpenseRepository
from tests.test_income_module import FakeIncomeRepository


class FakeAccountRepository:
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

    async def list_accounts(
        self, *, user_id: ObjectId, include_archived: bool = False
    ) -> list[dict[str, Any]]:
        rows = [
            dict(a)
            for a in self._db["accounts"].docs
            if a["user_id"] == user_id
            and not a.get("is_deleted", False)
            and (include_archived or not a.get("is_archived", False))
        ]
        rows.sort(key=lambda a: str(a["name"]))
        return rows

    async def find_account_by_id(
        self, *, user_id: ObjectId, account_id: ObjectId
    ) -> dict[str, Any] | None:
        for a in self._db["accounts"].docs:
            if (
                a["_id"] == account_id
                and a["user_id"] == user_id
                and not a.get("is_deleted", False)
            ):
                return dict(a)
        return None

    async def find_account_by_name(self, *, user_id: ObjectId, name: str) -> dict[str, Any] | None:
        norm = name.strip().lower()
        for a in self._db["accounts"].docs:
            if (
                a["user_id"] == user_id
                and a.get("name_normalized") == norm
                and not a.get("is_deleted", False)
            ):
                return dict(a)
        return None

    async def clear_default_account(self, user_id: ObjectId) -> None:
        for a in self._db["accounts"].docs:
            if a["user_id"] == user_id:
                a["is_default"] = False

    async def create_account(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["accounts"].docs.append(copy)
        return dict(copy)

    async def update_account(
        self, *, user_id: ObjectId, account_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for a in self._db["accounts"].docs:
            if (
                a["_id"] == account_id
                and a["user_id"] == user_id
                and not a.get("is_deleted", False)
            ):
                a.update(updates)
                a["updated_at"] = datetime.now(UTC)
                return dict(a)
        return None

    async def account_has_transactions(self, *, user_id: ObjectId, account_id: ObjectId) -> bool:
        return any(
            tx["user_id"] == user_id and tx.get("account_id") == account_id
            for tx in self._db["transactions"].docs
        )

    async def soft_delete_account(self, *, user_id: ObjectId, account_id: ObjectId) -> bool:
        for a in self._db["accounts"].docs:
            if (
                a["_id"] == account_id
                and a["user_id"] == user_id
                and not a.get("is_deleted", False)
            ):
                a["is_deleted"] = True
                a["is_archived"] = True
                return True
        return False

    async def aggregate_account_flows(self, user_id: ObjectId) -> dict[ObjectId, tuple[int, int]]:
        flows: dict[ObjectId, list[int]] = {}
        for tx in self._db["transactions"].docs:
            if (
                tx["user_id"] != user_id
                or tx.get("is_deleted", False)
                or tx.get("status", "posted") != "posted"
            ):
                continue
            aid = tx["account_id"]
            pair = flows.setdefault(aid, [0, 0])
            amt = int(tx["amount_minor"])
            if tx["type"] == "income" or (
                tx["type"] == "transfer" and tx.get("transfer_direction") == "in"
            ):
                pair[0] += amt
            elif tx["type"] == "expense" or (
                tx["type"] == "transfer" and tx.get("transfer_direction") == "out"
            ):
                pair[1] += amt
        return {k: (v[0], v[1]) for k, v in flows.items()}

    async def find_transfer_by_idempotency_key(
        self, *, user_id: ObjectId, idempotency_key: str
    ) -> dict[str, Any] | None:
        for t in self._db["transfers"].docs:
            if t["user_id"] == user_id and t.get("idempotency_key") == idempotency_key:
                return dict(t)
        return None

    async def create_transfer_and_legs(
        self, *, transfer_doc: dict[str, Any], debit_leg: dict[str, Any], credit_leg: dict[str, Any]
    ) -> dict[str, Any]:
        tcopy = dict(transfer_doc)
        tid = ObjectId()
        tcopy["_id"] = tid
        self._db["transfers"].docs.append(tcopy)
        for leg in (debit_leg, credit_leg):
            lcopy = dict(leg)
            lcopy["_id"] = ObjectId()
            lcopy["transfer_group_id"] = tid
            self._db["transactions"].docs.append(lcopy)
        return dict(tcopy)

    async def list_transfers(self, user_id: ObjectId, limit: int = 50) -> list[dict[str, Any]]:
        rows = [dict(t) for t in self._db["transfers"].docs if t["user_id"] == user_id]
        rows.sort(key=lambda t: t["occurred_at"], reverse=True)
        return rows[:limit]

    async def find_transfer_by_id(
        self, *, user_id: ObjectId, transfer_id: ObjectId
    ) -> dict[str, Any] | None:
        for t in self._db["transfers"].docs:
            if t["_id"] == transfer_id and t["user_id"] == user_id:
                return dict(t)
        return None

    async def reverse_transfer_and_legs(
        self, *, user_id: ObjectId, transfer_id: ObjectId
    ) -> dict[str, Any] | None:
        for t in self._db["transfers"].docs:
            if t["_id"] == transfer_id and t["user_id"] == user_id and t.get("status") == "posted":
                t["status"] = "reversed"
                for tx in self._db["transactions"].docs:
                    if tx["user_id"] == user_id and tx.get("transfer_group_id") == transfer_id:
                        tx["status"] = "reversed"
                        tx["is_deleted"] = True
                return dict(t)
        return None

    async def list_account_transactions(
        self,
        *,
        user_id: ObjectId,
        account_id: ObjectId,
        q: str | None,
        tx_type: str | None,
        start_utc: datetime | None,
        end_utc: datetime | None,
        sort_order: int,
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int, dict[ObjectId, str]]:
        rows = [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("account_id") == account_id
            and not tx.get("is_deleted", False)
        ]
        if q:
            rows = [r for r in rows if q.lower() in str(r.get("title", "")).lower()]
        if tx_type:
            rows = [r for r in rows if r.get("type") == tx_type]
        rows.sort(key=lambda r: r["occurred_at"], reverse=sort_order < 0)
        total = len(rows)
        start = (page - 1) * page_size
        cats = {
            c["_id"]: str(c["name"]) for c in self._db["categories"].docs if c["user_id"] == user_id
        }
        return rows[start : start + page_size], total, cats


class FakeCategoryRepository:
    def __init__(self, db: InMemoryDatabase) -> None:
        self._db = db

    async def ensure_defaults(self, user_id: ObjectId) -> None:
        now = datetime.now(UTC)
        if not any(
            c["user_id"] == user_id and c["type"] == "income" and not c.get("is_deleted", False)
            for c in self._db["categories"].docs
        ):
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
                        "created_at": now,
                        "updated_at": now,
                    }
                )
        if not any(
            c["user_id"] == user_id and c["type"] == "expense" and not c.get("is_deleted", False)
            for c in self._db["categories"].docs
        ):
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
                        "created_at": now,
                        "updated_at": now,
                    }
                )

    async def list_categories(
        self, *, user_id: ObjectId, cat_type: str | None = None, include_archived: bool = True
    ) -> list[dict[str, Any]]:
        rows = [
            dict(c)
            for c in self._db["categories"].docs
            if c["user_id"] == user_id
            and not c.get("is_deleted", False)
            and (cat_type is None or c["type"] == cat_type)
            and (include_archived or c.get("is_active", True))
        ]
        rows.sort(key=lambda c: (c["type"], str(c["name"])))
        return rows

    async def find_category_by_id(
        self, *, user_id: ObjectId, category_id: ObjectId
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

    async def find_category_by_name(
        self, *, user_id: ObjectId, cat_type: str, name: str
    ) -> dict[str, Any] | None:
        norm = name.strip().lower()
        for c in self._db["categories"].docs:
            if (
                c["user_id"] == user_id
                and c["type"] == cat_type
                and c["name_normalized"] == norm
                and not c.get("is_deleted", False)
            ):
                return dict(c)
        return None

    async def create_category(self, doc: dict[str, Any]) -> dict[str, Any]:
        copy = dict(doc)
        copy["_id"] = ObjectId()
        self._db["categories"].docs.append(copy)
        return dict(copy)

    async def update_category(
        self, *, user_id: ObjectId, category_id: ObjectId, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and not c.get("is_deleted", False)
            ):
                c.update(updates)
                return dict(c)
        return None

    async def count_transactions_by_category(self, user_id: ObjectId) -> dict[ObjectId, int]:
        counts: dict[ObjectId, int] = {}
        for tx in self._db["transactions"].docs:
            if (
                tx["user_id"] == user_id
                and not tx.get("is_deleted", False)
                and tx.get("category_id")
            ):
                cid = tx["category_id"]
                counts[cid] = counts.get(cid, 0) + 1
        return counts

    async def reassign_category_transactions(
        self, *, user_id: ObjectId, from_category_id: ObjectId, to_category_id: ObjectId
    ) -> int:
        count = 0
        for tx in self._db["transactions"].docs:
            if tx["user_id"] == user_id and tx.get("category_id") == from_category_id:
                tx["category_id"] = to_category_id
                count += 1
        return count

    async def soft_delete_category(self, *, user_id: ObjectId, category_id: ObjectId) -> bool:
        for c in self._db["categories"].docs:
            if (
                c["_id"] == category_id
                and c["user_id"] == user_id
                and not c.get("is_deleted", False)
            ):
                c["is_deleted"] = True
                return True
        return False

    async def list_category_transactions(
        self, *, user_id: ObjectId, category_id: ObjectId, page: int, page_size: int
    ) -> tuple[list[dict[str, Any]], int]:
        rows = [
            dict(tx)
            for tx in self._db["transactions"].docs
            if tx["user_id"] == user_id
            and tx.get("category_id") == category_id
            and not tx.get("is_deleted", False)
        ]
        total = len(rows)
        start = (page - 1) * page_size
        return rows[start : start + page_size], total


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
    exp_repo = FakeExpenseRepository(fake_db)
    acct_repo = FakeAccountRepository(fake_db)
    cat_repo = FakeCategoryRepository(fake_db)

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
        app.dependency_overrides[get_expense_repository] = lambda: exp_repo
        app.dependency_overrides[get_account_repository] = lambda: acct_repo
        app.dependency_overrides[get_category_repository] = lambda: cat_repo
        with TestClient(app) as test_client:
            yield test_client


def _register_and_login(client: TestClient, email: str) -> str:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Account User",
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


def test_accounts_credit_cards_transfers_and_net_worth(client: TestClient) -> None:
    csrf = _register_and_login(client, "acct_user@example.com")

    # Reject sensitive fields like PIN/CVV
    bad_pin = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Unsafe", "account_type": "bank", "pin": "1234"},
    )
    assert bad_pin.status_code == 422

    # Create Savings ($2,000.00 opening) with masked account number
    sav = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "High Yield Savings",
            "account_type": "savings",
            "account_number_or_nickname": "9876543210",
            "currency": "USD",
            "opening_balance_minor": 200_000,
        },
    )
    assert sav.status_code == 201
    sav_data = sav.json()["data"]["account"]
    assert sav_data["masked_identifier"] == "****3210"
    sav_id = sav_data["id"]

    # Create Cash ($500.00 opening)
    cash = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Cash Wallet", "account_type": "cash", "opening_balance_minor": 50_000},
    )
    cash_id = cash.json()["data"]["account"]["id"]

    # Create Credit Card ($5,000 limit, $300.00 initial balance owed)
    cc = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Sapphire Card",
            "account_type": "credit_card",
            "opening_balance_minor": 30_000,
            "credit_limit_minor": 500_000,
            "billing_cycle_day": 15,
            "due_day": 5,
        },
    )
    assert cc.status_code == 201
    cc_data = cc.json()["data"]["account"]
    assert cc_data["is_liability"] is True
    assert cc_data["outstanding_liability_minor"] == 30_000
    assert cc_data["available_credit_minor"] == 470_000

    # Net worth: ($2,000 + $500) assets - $300 liability = $2,200.00 (220,000)
    summary = client.get("/api/v1/accounts/summary").json()["data"]
    assert summary["total_assets_minor"] == 250_000
    assert summary["total_liabilities_minor"] == 30_000
    assert summary["net_worth_minor"] == 220_000

    # Transfer $400.00 from Savings -> Cash with idempotency_key
    t1 = client.post(
        "/api/v1/accounts/transfers",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_account_id": sav_id,
            "destination_account_id": cash_id,
            "amount_minor": 40_000,
            "occurred_at": datetime.now(UTC).isoformat(),
            "idempotency_key": "tx-idem-001",
        },
    )
    assert t1.status_code == 201
    transfer_id = t1.json()["data"]["transfer"]["id"]

    # Duplicate idempotency_key returns existing transfer without double-deducting
    t_dup = client.post(
        "/api/v1/accounts/transfers",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_account_id": sav_id,
            "destination_account_id": cash_id,
            "amount_minor": 40_000,
            "occurred_at": datetime.now(UTC).isoformat(),
            "idempotency_key": "tx-idem-001",
        },
    )
    assert t_dup.status_code == 201
    assert t_dup.json()["data"]["transfer"]["id"] == transfer_id

    assert (
        client.get(f"/api/v1/accounts/{sav_id}").json()["data"]["account"]["current_balance_minor"]
        == 160_000
    )
    assert (
        client.get(f"/api/v1/accounts/{cash_id}").json()["data"]["account"]["current_balance_minor"]
        == 90_000
    )
    # Net worth unchanged by internal transfer
    assert client.get("/api/v1/accounts/summary").json()["data"]["net_worth_minor"] == 220_000

    # Reverse transfer -> restores original balances
    rev = client.post(
        f"/api/v1/accounts/transfers/{transfer_id}/reverse", headers={"X-CSRF-Token": csrf}
    )
    assert rev.status_code == 200
    assert (
        client.get(f"/api/v1/accounts/{sav_id}").json()["data"]["account"]["current_balance_minor"]
        == 200_000
    )
    assert (
        client.get(f"/api/v1/accounts/{cash_id}").json()["data"]["account"]["current_balance_minor"]
        == 50_000
    )

    # Deleting an account with transaction history archives it rather than destroying history
    del_sav = client.delete(f"/api/v1/accounts/{sav_id}", headers={"X-CSRF-Token": csrf})
    assert del_sav.status_code == 200
    assert "archived" in del_sav.json()["data"]["message"].lower()


def test_cross_currency_transfer_and_categories_reassignment(client: TestClient) -> None:
    csrf = _register_and_login(client, "fx_cat@example.com")

    usd_acct = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "USD Bank",
            "account_type": "bank",
            "currency": "USD",
            "opening_balance_minor": 100_000,
        },
    ).json()["data"]["account"]["id"]
    eur_acct = client.post(
        "/api/v1/accounts",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "EUR Wallet",
            "account_type": "digital_wallet",
            "currency": "EUR",
            "opening_balance_minor": 0,
        },
    ).json()["data"]["account"]["id"]

    # Missing exchange_rate rejected
    no_rate = client.post(
        "/api/v1/accounts/transfers",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_account_id": usd_acct,
            "destination_account_id": eur_acct,
            "amount_minor": 10_000,
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    assert no_rate.status_code == 400
    assert no_rate.json()["error"]["code"] == "EXCHANGE_RATE_REQUIRED"

    # Valid cross-currency transfer: $100.00 * 0.92 = €92.00
    with_rate = client.post(
        "/api/v1/accounts/transfers",
        headers={"X-CSRF-Token": csrf},
        json={
            "source_account_id": usd_acct,
            "destination_account_id": eur_acct,
            "amount_minor": 10_000,
            "exchange_rate": "0.92",
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    assert with_rate.status_code == 201
    assert with_rate.json()["data"]["transfer"]["destination_amount_minor"] == 9_200

    # Category creation, duplicate prevention, and reassignment
    c1 = client.post(
        "/api/v1/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Coffee Shops", "type": "expense", "color": "#C69A50"},
    )
    assert c1.status_code == 201
    c1_id = c1.json()["data"]["category"]["id"]

    dup = client.post(
        "/api/v1/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "coffee shops", "type": "expense"},
    )
    assert dup.status_code == 409

    c2_id = client.post(
        "/api/v1/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Dining", "type": "expense"},
    ).json()["data"]["category"]["id"]

    # Create expense under c1, then reassign c1 -> c2
    client.post(
        "/api/v1/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Latte",
            "amount_minor": 550,
            "category_id": c1_id,
            "account_id": usd_acct,
            "occurred_at": datetime.now(UTC).isoformat(),
        },
    )
    reassign = client.delete(
        f"/api/v1/categories/{c1_id}?reassign_to_category_id={c2_id}",
        headers={"X-CSRF-Token": csrf},
    )
    assert reassign.status_code == 200
    assert "Reassigned 1 transaction" in reassign.json()["data"]["message"]
    c2_txs = client.get(f"/api/v1/categories/{c2_id}/transactions").json()["data"]
    assert c2_txs["total_items"] == 1
