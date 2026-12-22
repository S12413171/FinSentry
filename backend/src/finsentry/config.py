"""Environment-backed application settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Local and deployment configuration, with safe development defaults."""

    model_config = SettingsConfigDict(
        env_prefix="FINSENTRY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./finsentry.db"
    policy_version: str = "foundation-v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    session_ttl_seconds: int = 1800
    demo_customer_password: str = ""
    demo_operator_password: str = ""
    llm_provider: str = "disabled"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    transfer_max_amount_minor: int = 10_000_000


@lru_cache
def get_settings() -> Settings:
    """Return cached settings for the running application."""
    return Settings()
