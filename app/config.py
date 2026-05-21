"""Загрузка конфигурации из .env (через pydantic-settings).

Все остальные модули импортируют settings из этого файла. Один источник правды.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ----- Postgres -----
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "cryptosignals"
    db_user: str = "cryptobot"
    db_password: str = Field(default="", description="Пароль БД из .env")

    # ----- Redis -----
    redis_host: str = "localhost"
    redis_port: int = 6379

    # ----- Anthropic (не используется в MVP, но загружаем заранее) -----
    anthropic_api_key: str = ""
    haiku_model: str = "claude-haiku-4-5-20251001"
    sonnet_model: str = "claude-sonnet-4-6"

    # ----- Telegram -----
    telegram_bot_token: str = ""
    telegram_main_channel_id: int = 0
    telegram_debug_channel_id: int = 0
    telegram_owner_user_id: int = 0

    # ----- Telethon (этап 2) -----
    telethon_api_id: str = ""
    telethon_api_hash: str = ""
    telethon_session_name: str = "cryptobot"

    # ----- External APIs (этап 3) -----
    coingecko_api_key: str = ""
    etherscan_api_key: str = ""
    coinmarketcal_api_key: str = ""

    # ----- Лимиты и фичефлаги -----
    daily_llm_budget_usd: float = 2.0
    enable_debug_channel: bool = True

    # ----- Источники -----
    binance_poll_interval_seconds: int = 30
    http_timeout_seconds: int = 20

    # ----- Окружение -----
    env: Literal["development", "production"] = "production"
    log_level: str = "INFO"

    @property
    def database_url(self) -> str:
        """SQLAlchemy/asyncpg DSN."""
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def database_url_sync(self) -> str:
        """Синхронный DSN (нужен для alembic-offline и psql)."""
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# Singleton для удобства: `from app.config import settings`
settings = get_settings()
