from functools import lru_cache
from typing import Literal

from pydantic import EmailStr, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded and validated from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_NAME: str = Field(default="Expense Manager API", min_length=1, max_length=100)
    API_V1_PREFIX: str = Field(default="/api/v1", pattern=r"^/[a-zA-Z0-9/_-]+$")
    FRONTEND_BASE_URL: str = Field(default="http://localhost:3000")

    MONGODB_URI: str = Field(..., min_length=10)
    MONGODB_DATABASE: str = Field(default="expense_manager", min_length=1, max_length=64)
    MONGODB_CONNECT_TIMEOUT_MS: int = Field(default=5000, ge=500, le=60000)
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = Field(default=5000, ge=500, le=60000)

    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    CORS_ORIGINS: str = Field(default="http://localhost:3000")

    # JWT & Session Security
    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=5, le=60)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=30)
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = Field(default=24, ge=1, le=72)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=120)

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None

    # Initial Owner Provisioning
    INITIAL_ADMIN_EMAIL: EmailStr | None = None
    INITIAL_ADMIN_ENABLED: bool = True

    # Private Receipt / Attachment Storage
    PRIVATE_UPLOAD_DIR: str = "./private_uploads"
    MAX_ATTACHMENT_SIZE_BYTES: int = Field(default=5 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)

    # SMTP Configuration
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    @field_validator("MONGODB_URI")
    @classmethod
    def validate_mongodb_uri(cls, value: str) -> str:
        """Ensure MongoDB URI uses a valid scheme."""
        if not value.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'")
        return value

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Reject insecure CORS, cookie, or secret settings in production."""
        origins = self.cors_origins_list
        if self.APP_ENV == "production":
            if "*" in origins or not origins:
                raise ValueError("Wildcard or empty CORS_ORIGINS is not allowed in production")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be true in production")
            if "change_me" in self.JWT_SECRET_KEY.lower():
                raise ValueError("JWT_SECRET_KEY must be replaced with a real secret in production")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        """Return True when running in production."""
        return self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
