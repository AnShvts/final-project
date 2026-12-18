from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

    database_url: str
    token_secret: SecretStr = Field(min_length=32)
    token_ttl_seconds: int = Field(default=3600, gt=0)

    calendar_base_url: str = "https://isdayoff.ru"
    calendar_connect_timeout: float = Field(default=1.0, gt=0)
    calendar_read_timeout: float = Field(default=1.0, gt=0)
    calendar_attempts: int = Field(default=3, ge=1, le=5)
    calendar_cache_size: int = Field(default=2048, ge=1)
    calendar_fallback_ttl: float = Field(default=30, gt=0)

    expire_interval: float = Field(default=1.0, gt=0)

    alice_password: SecretStr
    bob_password: SecretStr
    admin_password: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()