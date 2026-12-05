import asyncio
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import jwt
import pytest
from app.api.dependencies import get_auth_repository
from app.core.config import Settings
from app.core.security import UserRole, hash_token
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.services.owner_bootstrap import provision_initial_owner
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import ReturnDocument


class _InsertResult:
    def __init__(self, inserted_id: ObjectId) -> None:
        self.inserted_id = inserted_id


class _UpdateResult:
    def __init__(self, modified_count: int) -> None:
        self.modified_count = modified_count


class _InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, field: str, direction: int) -> "_InMemoryCursor":
        self._docs.sort(
            key=lambda d: d.get(field) or datetime.min.replace(tzinfo=UTC), reverse=direction < 0
        )
        return self

    async def to_list(self, length: int = 100) -> list[dict[str, Any]]:
        return [dict(d) for d in self._docs[:length]]


def _matches(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    for key, expected in filt.items():
        val = doc.get(key)
        if isinstance(expected, dict) and "$gt" in expected:
            if val is None:
                return False
            cmp_val = val.replace(tzinfo=UTC) if val.tzinfo is None else val
            target = expected["$gt"]
            if cmp_val <= target:
                return False
        elif val != expected:
            return False
    return True


class InMemoryCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    async def find_one(self, filt: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, filt):
                return dict(doc)
        return None

    async def insert_one(self, doc: dict[str, Any]) -> _InsertResult:
        copy = dict(doc)
        copy.setdefault("_id", ObjectId())
        self.docs.append(copy)
        return _InsertResult(copy["_id"])

    async def update_one(self, filt: dict[str, Any], update: dict[str, Any]) -> _UpdateResult:
        for doc in self.docs:
            if _matches(doc, filt):
                if "$set" in update:
                    doc.update(update["$set"])
                return _UpdateResult(1)
        return _UpdateResult(0)

    async def update_many(self, filt: dict[str, Any], update: dict[str, Any]) -> _UpdateResult:
        count = 0
        for doc in self.docs:
            if _matches(doc, filt):
                if "$set" in update:
                    doc.update(update["$set"])
                count += 1
        return _UpdateResult(count)

    async def delete_many(self, filt: dict[str, Any]) -> None:
        self.docs = [d for d in self.docs if not _matches(d, filt)]

    async def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        return_document: ReturnDocument = ReturnDocument.AFTER,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, filt):
                before = dict(doc)
                if "$set" in update:
                    doc.update(update["$set"])
                return dict(doc) if return_document == ReturnDocument.AFTER else before
        return None

    def find(self, filt: dict[str, Any]) -> _InMemoryCursor:
        return _InMemoryCursor([dict(d) for d in self.docs if _matches(d, filt)])


class InMemoryDatabase:
    def __init__(self) -> None:
        self._cols: dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._cols:
            self._cols[name] = InMemoryCollection()
        return self._cols[name]


@pytest.fixture
def auth_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        APP_NAME="Expense Manager Test",
        API_V1_PREFIX="/api/v1",
        MONGODB_URI="mongodb://localhost:27017",
        MONGODB_DATABASE="expense_manager_test",
        JWT_SECRET_KEY="test-only-jwt-secret-key-with-at-least-32-characters-1234",
        INITIAL_ADMIN_EMAIL="ritesh.work.1510@gmail.com",
        INITIAL_ADMIN_ENABLED=True,
        SMTP_ENABLED=False,
    )


@pytest.fixture
def fake_db() -> InMemoryDatabase:
    return InMemoryDatabase()


@pytest.fixture
def client(
    auth_settings: Settings,
    fake_db: InMemoryDatabase,
) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    repo = AuthRepository(fake_db)  # type: ignore[arg-type]

    with (
        patch("app.main.db_manager.connect", new=AsyncMock()),
        patch("app.main.db_manager.close", new=AsyncMock()),
        patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)),
        patch("app.main.db_manager.get_database", return_value=fake_db),
        patch("app.main.ensure_indexes", new=AsyncMock()),
    ):
        app = create_app(auth_settings)
        app.dependency_overrides[get_auth_repository] = lambda: repo
        with TestClient(app) as test_client:
            yield test_client


def _register_user(
    client: TestClient,
    *,
    email: str = "alice@example.com",
    password: str = "StrongPass1!",
    full_name: str = "Alice Doe",
) -> Any:
    return client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "terms_accepted": True,
        },
    )


def _login_user(
    client: TestClient,
    *,
    email: str = "alice@example.com",
    password: str = "StrongPass1!",
) -> Any:
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


def test_registration_and_duplicate_prevention(client: TestClient) -> None:
    res1 = _register_user(client)
    assert res1.status_code == 201
    assert res1.json()["data"]["user"]["role"] == "USER"

    res2 = _register_user(client, email="ALICE@example.com")
    assert res2.status_code == 409
    assert res2.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_invalid_email_and_additional_value_rejected(client: TestClient) -> None:
    res_bad = _register_user(client, email="8980614160@.com")
    assert res_bad.status_code == 422

    res_weak = _register_user(client, email="bob@example.com", password="weak")
    assert res_weak.status_code == 422


def test_role_escalation_blocked_on_register_and_profile(client: TestClient) -> None:
    res_owner = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Attacker",
            "email": "attacker@example.com",
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
            "terms_accepted": True,
            "role": "OWNER",
        },
    )
    assert res_owner.status_code == 422

    _register_user(client, email="user1@example.com")
    login_res = _login_user(client, email="user1@example.com")
    csrf = login_res.cookies.get("csrf_token")
    assert csrf

    patch_res = client.patch(
        "/api/v1/users/me",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Updated", "role": "ADMIN"},
    )
    assert patch_res.status_code == 422


def test_unauthorized_and_expired_access_token(
    client: TestClient,
    auth_settings: Settings,
) -> None:
    unauth = client.get("/api/v1/users/me")
    assert unauth.status_code == 401

    expired_jwt = jwt.encode(
        {
            "sub": str(ObjectId()),
            "role": "USER",
            "sid": str(ObjectId()),
            "type": "access",
            "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
            "iat": int((datetime.now(UTC) - timedelta(minutes=20)).timestamp()),
        },
        auth_settings.JWT_SECRET_KEY,
        algorithm=auth_settings.JWT_ALGORITHM,
    )
    res_exp = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {expired_jwt}"},
    )
    assert res_exp.status_code == 401
    assert res_exp.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_csrf_enforced_on_authenticated_mutations(client: TestClient) -> None:
    _register_user(client, email="csrf@example.com")
    login_res = _login_user(client, email="csrf@example.com")
    assert login_res.status_code == 200

    missing_csrf = client.patch("/api/v1/users/me", json={"full_name": "No CSRF"})
    assert missing_csrf.status_code == 403
    assert missing_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    csrf = login_res.cookies.get("csrf_token")
    assert csrf
    ok_res = client.patch(
        "/api/v1/users/me",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "With CSRF"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["data"]["user"]["full_name"] == "With CSRF"


def test_refresh_rotation_reuse_detection_and_concurrency(
    client: TestClient,
    fake_db: InMemoryDatabase,
) -> None:
    _register_user(client, email="rot@example.com")
    login_res = _login_user(client, email="rot@example.com")
    old_refresh = login_res.cookies.get("refresh_token")
    csrf1 = login_res.cookies.get("csrf_token")
    assert old_refresh and csrf1

    # Valid rotation
    r1 = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf1})
    assert r1.status_code == 200
    new_refresh = r1.cookies.get("refresh_token")
    csrf2 = r1.cookies.get("csrf_token")
    assert new_refresh and new_refresh != old_refresh
    assert csrf2

    # Simulate concurrent/stale refresh with old token -> rejected
    client.cookies.set("refresh_token", old_refresh)
    r_stale = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})
    assert r_stale.status_code == 401

    # Simulate reuse of a revoked session token -> revokes family
    session_doc = fake_db["sessions"].docs[0]
    session_doc["revoked_at"] = datetime.now(UTC)
    client.cookies.set("refresh_token", new_refresh)
    r_reused = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})
    assert r_reused.status_code == 401
    assert r_reused.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"


def test_password_reset_expiration_and_session_revocation_isolation(
    client: TestClient,
    fake_db: InMemoryDatabase,
) -> None:
    _register_user(client, email="usera@example.com")
    _register_user(client, email="userb@example.com")

    # User A requests reset, expire token manually
    client.post("/api/v1/auth/forgot-password", json={"email": "usera@example.com"})
    reset_doc = fake_db["password_reset_tokens"].docs[0]
    reset_doc["expires_at"] = datetime.now(UTC) - timedelta(minutes=1)

    res_expired = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": "x" * 32,
            "new_password": "NewStrongPass1!",
            "confirm_password": "NewStrongPass1!",
        },
    )
    assert res_expired.status_code == 400

    # User B logs in and creates a session
    login_b = _login_user(client, email="userb@example.com")
    assert login_b.status_code == 200
    sessions_b = client.get("/api/v1/sessions").json()["data"]["sessions"]
    b_session_id = sessions_b[0]["id"]

    # User A logs in and tries to revoke User B's session -> 404 (cross-user isolation)
    login_a = _login_user(client, email="usera@example.com")
    csrf_a = login_a.cookies.get("csrf_token")
    assert csrf_a
    cross_del = client.delete(
        f"/api/v1/sessions/{b_session_id}",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert cross_del.status_code == 404

    # User A revokes own session
    sessions_a = client.get("/api/v1/sessions").json()["data"]["sessions"]
    a_session_id = sessions_a[0]["id"]
    own_del = client.delete(
        f"/api/v1/sessions/{a_session_id}",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert own_del.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 401


@pytest.mark.asyncio
async def test_owner_bootstrap_idempotency_and_preservation(
    auth_settings: Settings,
    fake_db: InMemoryDatabase,
) -> None:
    repo = AuthRepository(fake_db)  # type: ignore[arg-type]

    first = await provision_initial_owner(
        repo=repo,
        settings=auth_settings,
        bootstrap_password="OwnerBootstrapPass1!",
    )
    assert first.created is True
    assert first.email == "ritesh.work.1510@gmail.com"

    owner_doc = await repo.find_user_by_email("ritesh.work.1510@gmail.com")
    assert owner_doc is not None
    assert owner_doc["role"] == UserRole.OWNER.value
    assert owner_doc["email_verified"] is True
    original_hash = owner_doc["password_hash"]

    # Second run must be idempotent and preserve existing password hash
    second = await provision_initial_owner(
        repo=repo,
        settings=auth_settings,
        bootstrap_password="DifferentPassword2!",
    )
    assert second.created is False
    owner_doc_after = await repo.find_user_by_email("ritesh.work.1510@gmail.com")
    assert owner_doc_after is not None
    assert owner_doc_after["password_hash"] == original_hash
    assert len(fake_db["users"].docs) == 1


@pytest.mark.asyncio
async def test_concurrent_refresh_single_winner(
    auth_settings: Settings,
    fake_db: InMemoryDatabase,
) -> None:
    from app.services.auth_service import AuthService
    from app.services.email_service import EmailService

    repo = AuthRepository(fake_db)  # type: ignore[arg-type]
    service = AuthService(
        repo=repo, email_service=EmailService(auth_settings), settings=auth_settings
    )
    user = await repo.create_user(
        full_name="Concurrent User",
        email="conc@example.com",
        password_hash=hash_token("pass"),
        role=UserRole.USER,
        email_verified=True,
    )
    raw_token = "concurrent_refresh_token_1234567890"
    await repo.create_session(
        user_id=user["_id"],
        token_hash=hash_token(raw_token),
        family_id="fam1",
        expires_at=datetime.now(UTC) + timedelta(days=1),
        user_agent="pytest",
        ip_address="127.0.0.1",
    )

    results = await asyncio.gather(
        service.refresh(raw_token, ip_address="127.0.0.1", user_agent="pytest"),
        service.refresh(raw_token, ip_address="127.0.0.1", user_agent="pytest"),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
