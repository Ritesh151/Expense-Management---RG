from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated test settings."""
    return Settings(
        APP_ENV="test",
        APP_NAME="Expense Manager Test API",
        API_V1_PREFIX="/api/v1",
        MONGODB_URI="mongodb://localhost:27017",
        MONGODB_DATABASE="expense_manager_test",
        LOG_LEVEL="INFO",
        CORS_ORIGINS="http://localhost:3000",
        JWT_SECRET_KEY="test-only-jwt-secret-key-with-at-least-32-characters-1234",
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Create a FastAPI TestClient with mocked DB connection lifecycle."""
    with (
        patch("app.main.db_manager.connect", new=AsyncMock()),
        patch("app.main.db_manager.close", new=AsyncMock()),
        patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)),
        patch("app.main.db_manager.get_database", return_value=object()),
        patch("app.main.ensure_indexes", new=AsyncMock()),
    ):
        app = create_app(test_settings)
        with TestClient(app) as test_client:
            yield test_client


def test_root_info(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["name"] == "Expense Manager Test API"
    assert payload["data"]["api_prefix"] == "/api/v1"
    assert "X-Request-ID" in response.headers


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "ok"


def test_database_health_ok(client: TestClient) -> None:
    with patch("app.main.db_manager.ping", new=AsyncMock(return_value=True)):
        response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "ok"
    assert payload["data"]["database"] == "expense_manager_test"


def test_database_health_unavailable(client: TestClient) -> None:
    with patch("app.main.db_manager.ping", new=AsyncMock(return_value=False)):
        response = client.get("/health/database")
    assert response.status_code == 503
    payload = response.json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_api_v1_info(client: TestClient) -> None:
    response = client.get("/api/v1/info")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["version"] == "v1"


def test_settings_rejects_wildcard_cors_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            MONGODB_URI="mongodb://localhost:27017",
            CORS_ORIGINS="*",
            COOKIE_SECURE=True,
            JWT_SECRET_KEY="a-very-secure-production-secret-key-at-least-32-chars",
        )


def test_settings_rejects_invalid_mongodb_uri() -> None:
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="development",
            MONGODB_URI="http://localhost:27017",
            JWT_SECRET_KEY="a-very-secure-development-secret-key-at-least-32-chars",
        )
