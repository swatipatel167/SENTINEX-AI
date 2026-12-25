from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SENTINEX AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    # Database: SQLite fallback by default so app runs locally with one command
    DATABASE_URL: str = "sqlite:///./sentinex.db"

    # Security / JWT Cookie
    JWT_SECRET_KEY: str = "sentinex-local-dev-secret-change-this-in-production-2026-buildathon"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    COOKIE_NAME: str = "sentinex_access_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # Rate limit (login attempts per window)
    LOGIN_RATE_LIMIT_MAX: int = 12
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Seeded Admin Account
    ADMIN_SEED_EMAIL: str = "owner@sentinex.ai"
    ADMIN_SEED_PASSWORD: str = "SentinexAdmin#2026"
    ADMIN_SEED_NAME: str = "Masti Patel"

    # Multi-Agent Orchestration
    AGENT_MODE: Literal["mock", "live"] = "mock"
    LLM_PROVIDER: str = "openai"
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"

    # Optional external connector stubs
    ERP_WEBHOOK_URL: str = ""
    POS_WEBHOOK_URL: str = ""
    CONNECTOR_TIMEOUT_SECONDS: int = 15

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
