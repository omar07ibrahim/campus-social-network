"""Application settings, read from environment variables or a local ``.env`` file.

Every setting the product needs is listed in ``backend/.env.example``.
"""

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration. Field names map to upper-case environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./campusconnect.db"
    # Empty means "use the secret in JWT_SECRET_FILE, creating it with a random value on first
    # start". Sessions and WebSocket reconnects then survive a backend restart without setup.
    jwt_secret: str = ""
    jwt_secret_file: str = ".jwt_secret"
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


def load_or_create_secret(path: Path) -> str:
    """Return the secret stored in ``path``, writing a new random one (mode 600) if missing.

    A secret generated in memory would change on every restart and invalidate every token,
    so a restarted backend would sign everyone out instead of letting clients reconnect.
    """
    if path.exists():
        stored = path.read_text().strip()
        if stored:
            return stored
    secret = secrets.token_urlsafe(32)
    path.write_text(secret + "\n")
    path.chmod(0o600)
    return secret


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, filling in the JWT secret from a local file if unset."""
    settings = Settings()
    if not settings.jwt_secret:
        settings.jwt_secret = load_or_create_secret(Path(settings.jwt_secret_file))
    return settings
