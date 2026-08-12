
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str
    
    redis_host: str
    redis_password: str
    redis_port: int


@lru_cache
def get_settings():
    """Return a cached Settings instance.

    Uses lru_cache so the same Settings object is reused throughout the application.

    Returns:
        Settings: The application configuration instance.
    """
    return Settings()
