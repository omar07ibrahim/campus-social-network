"""Application settings, read from environment variables or a local ``.env`` file.

Every setting the product needs is listed in ``backend/.env.example``.
"""

import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration. Field names map to upper-case environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./campusconnect.db"
    # Empty means "generate a random secret at start-up": fine for local use, but every
    # restart signs everyone out. Set JWT_SECRET in .env to keep sessions across restarts.
    jwt_secret: str = ""
    jwt_expire_minutes: int = 480
    allowed_email_domain: str = "mbzuai.ac.ae"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    llm_timeout_seconds: float = 20.0
    summary_min_comments: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS_ORIGINS as a list (comma-separated in the environment)."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, filling in a random JWT secret if none is set."""
    settings = Settings()
    if not settings.jwt_secret:
        settings.jwt_secret = secrets.token_urlsafe(32)
    return settings
