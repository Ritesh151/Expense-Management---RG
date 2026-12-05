import asyncio
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import get_auth_repository
from app.core.config import Settings
from app.main import create_app
from app.middleware.rate_limit import rate_limiter
from app.repositories.auth_repository import AuthRepository
from app.services.email_service import EmailService
from fastapi.testclient import TestClient

from tests.test_auth_security import InMemoryDatabase


@pytest.fixture()
def i18n_client() -> Generator[TestClient, None, None]:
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

    with (
        patch("app.main.db_manager.connect", new=AsyncMock()),
        patch("app.main.db_manager.close", new=AsyncMock()),
        patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)),
        patch("app.main.db_manager.get_database", return_value=db),
        patch("app.main.ensure_indexes", new=AsyncMock()),
        TestClient(app) as client,
    ):
        yield client


def test_user_locale_preference_persistence_and_bilingual_emails(
    i18n_client: TestClient,
) -> None:
    res = i18n_client.post(
        "/api/v1/auth/register",
        json={
            "email": "i18n-user@example.com",
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "full_name": "I18n User",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201
    assert res.json()["data"]["user"]["preferred_locale"] == "en"

    login = i18n_client.post(
        "/api/v1/auth/login",
        json={"email": "i18n-user@example.com", "password": "StrongPassword!123"},
    )
    assert login.status_code == 200
    csrf = {"X-CSRF-Token": login.cookies.get("csrf_token") or ""}

    get_pref = i18n_client.get("/api/v1/users/preferences")
    assert get_pref.status_code == 200
    assert get_pref.json()["data"]["preferred_locale"] == "en"

    bad_pref = i18n_client.patch(
        "/api/v1/users/preferences",
        headers=csrf,
        json={"preferred_locale": "fr"},
    )
    assert bad_pref.status_code == 422

    upd_pref = i18n_client.patch(
        "/api/v1/users/preferences",
        headers=csrf,
        json={"preferred_locale": "gu"},
    )
    assert upd_pref.status_code == 200
    assert upd_pref.json()["data"]["preferred_locale"] == "gu"

    me = i18n_client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["data"]["user"]["preferred_locale"] == "gu"

    # Bilingual email template check
    email_svc = EmailService(Settings(APP_ENV="test", SMTP_ENABLED=False))
    res_gu = asyncio.run(
        email_svc.send_localized_email(
            to_email="i18n-user@example.com",
            template_key="verify_email",
            locale="gu",
            link="https://example.com/verify",
        )
    )
    assert res_gu.sent is False
