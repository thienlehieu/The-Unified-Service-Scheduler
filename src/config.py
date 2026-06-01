"""Application configuration loaded from environment variables."""
from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://scheduler:scheduler@localhost:5432/scheduler",
        description="Async PostgreSQL connection URL",
    )
    db_pool_size: int = Field(default=10, ge=1)
    db_max_overflow: int = Field(default=20, ge=0)

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )
    cache_ttl_seconds: int = Field(
        default=300,
        ge=1,
        description="TTL for reference-data Redis cache entries",
    )

    # Application
    app_env: str = Field(default="production")
    app_secret_key: str = Field(
        default="change-me",
        description="Secret key for JWT validation middleware",
    )

    # Logging
    log_level: str = Field(default="INFO")

    @property
    def is_development(self) -> bool:
        return self.app_env.lower() == "development"


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
