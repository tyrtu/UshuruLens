"""Typed application configuration loaded from environment variables / ``.env``.

All settings use the ``USHURULENS_`` prefix. The defaults are safe, local-only demo
values; ``USHURULENS_SECRET_KEY`` must be supplied for production runs.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_prefix="USHURULENS_",
        extra="ignore",
        case_sensitive=False,
    )

    # Core
    app_name: str = "UshuruLens"
    version: str = "0.1.0"
    environment: str = "development"  # development | test | production
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # Security / auth (demo)
    secret_key: str = _DEV_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    login_rate_limit_attempts: int = 10
    login_rate_limit_window_seconds: int = 300

    # Demo accounts (seeded; clearly fake)
    demo_admin_username: str = "admin"
    demo_admin_password: str = "AdminDemo123!"
    demo_analyst_username: str = "analyst"
    demo_analyst_password: str = "AnalystDemo123!"

    # Database
    database_url: str = "sqlite:///./ushurulens.db"
    sql_echo: bool = False

    # CORS — comma-separated allowlist, never a wildcard with credentials
    cors_origins: str = "http://localhost:5173,http://localhost:4173"

    # Demo data controls
    allow_demo_reset: bool = True
    default_seed: int = 42
    default_business_count: int = 300
    default_transaction_count: int = 10000
    dataset_window_months: int = 9

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @model_validator(mode="after")
    def _enforce_production_secret(self) -> Settings:
        if self.is_production and self.secret_key == _DEV_SECRET:
            raise ValueError(
                "USHURULENS_SECRET_KEY must be set to a strong value when "
                "USHURULENS_ENVIRONMENT=production"
            )
        return self

    @model_validator(mode="after")
    def _normalise_database_url(self) -> Settings:
        # Managed hosts (Render, Heroku and others) hand out URLs without a driver, e.g.
        # ``postgres://…``. SQLAlchemy cannot pick the installed psycopg 3 driver from those, so
        # spell it out. URLs that already name a driver (and the SQLite fallback) are untouched.
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                self.database_url = "postgresql+psycopg://" + self.database_url[len(prefix) :]
                break
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
