"""Settings from environment variables (prefix ``FORESIGHT_``). Secrets have no defaults."""

import logging
import re
import secrets
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FORESIGHT_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./foresight.db"
    rate_limit_storage: str = "memory://"  # "database" or redis://host:6379 to share limits across instances
    artifacts_dir: str = "artifacts"
    static_dir: str = ""  # serve the built web app from here too (one-container hosting)
    demo: bool = False  # let visitors enter a shared analyst account without a password
    signup: bool = False  # let anyone create an account; each then sees only their own records

    jwt_secret: SecretStr = SecretStr("")
    access_token_minutes: int = Field(15, ge=1, le=60)
    refresh_token_days: int = Field(7, ge=1, le=30)

    admin_username: str = "admin"
    admin_password: SecretStr = SecretStr("")

    cors_origins: list[str] = ["http://localhost:5173"]
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "testserver"]
    enable_docs: bool | None = None

    limit_default: str = "300/minute"
    limit_login: str = "10/minute"
    limit_predict: str = "60/minute"
    limit_signup: str = "5/hour"
    limit_second_factor: str = "20/day"  # tries at a six-digit code, per account
    max_body_bytes: int = 12_000_000  # logs and recordings are large

    @field_validator("database_url")
    @classmethod
    def _installed_driver(cls, url: str) -> str:
        """Hosted PostgreSQL hands out postgres:// or postgresql:// addresses: name the driver we ship."""
        return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @property
    def docs_enabled(self) -> bool:
        return not self.production if self.enable_docs is None else self.enable_docs

    @model_validator(mode="after")
    def _check_secrets(self):
        secret = self.jwt_secret.get_secret_value()
        if len(secret) >= 32:
            return self
        if self.production or secret:
            raise ValueError("FORESIGHT_JWT_SECRET must be at least 32 characters")
        logger.warning("FORESIGHT_JWT_SECRET not set: using a random one, sessions end on restart")
        self.jwt_secret = SecretStr(secrets.token_urlsafe(48))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
