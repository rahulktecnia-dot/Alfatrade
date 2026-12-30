from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["dev", "test", "prod"] = "dev"
    secret_key: str = Field(default="dev-insecure-secret-key-change-in-prod", min_length=16)
    encryption_key: str = Field(default="")

    database_url: str = "postgresql+psycopg://alphadesk:alphadesk@localhost:5432/alphadesk"
    redis_url: str = "redis://localhost:6379/0"

    # Non-negotiable safety defaults (BUILD_SPEC Section 1, Rule 4)
    mode: Literal["paper", "approval", "auto"] = "paper"
    auto_mode_enabled: bool = False

    # Zerodha Kite Connect
    kite_api_key: str = ""
    kite_api_secret: str = ""
    kite_redirect_url: str = "http://localhost:8000/api/auth/kite/callback"

    # LLM providers
    anthropic_api_key: str = ""
    google_api_key: str = ""
    openai_api_key: str = ""
    deepseek_api_key: str = ""
    llm_daily_budget_inr: float = 500.0

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Single-user authentication
    admin_password_hash: str = ""
    totp_secret: str = ""
    jwt_expire_minutes: int = 480
    allowed_ips: str = ""

    def secret_values(self) -> list[str]:
        """Return non-empty secret strings that must never appear in logs."""
        candidates = [
            self.secret_key,
            self.encryption_key,
            self.kite_api_key,
            self.kite_api_secret,
            self.anthropic_api_key,
            self.google_api_key,
            self.openai_api_key,
            self.deepseek_api_key,
            self.telegram_bot_token,
            self.admin_password_hash,
            self.totp_secret,
        ]
        return [val for val in candidates if val and len(val) >= 6]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
