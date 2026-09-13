from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ATLAS_",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://atlas:atlas@localhost:5432/atlas"
    redis_url: str = "redis://localhost:6379/0"
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    market_stream: str = "atlas:market-events"
    market_channel: str = "atlas:market-live"
    market_dead_letter_stream: str = "atlas:market-events:dead-letter"
    market_consumer_group: str = "market-persistence"
    stream_max_length: int = 100_000
    worker_batch_size: int = 100
    worker_block_milliseconds: int = 5_000
    worker_pending_idle_milliseconds: int = 60_000

    database_pool_size: int = 10
    database_max_overflow: int = 20

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
