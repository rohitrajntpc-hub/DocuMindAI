from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", hide_input_in_errors=True
    )
    app_environment: Literal["development", "production"] = "development"

    postgres_user: str = "documind"
    postgres_db: str = "documind"
    postgres_password: SecretStr = SecretStr("")
    postgres_host: str = "localhost"
    postgres_port: int = 55432

    jwt_secret: SecretStr = SecretStr("")
    cookie_secure: bool = True
    public_web_url: str = "http://127.0.0.1:5173"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    auth_rate_limit: int = 20
    auth_require_email_verification: bool = True
    redis_url: str = "redis://127.0.0.1:6379/0"
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_starttls: bool = False
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_sender: str = "auth@documind.local"

    document_storage: Path = Path("storage")
    document_max_bytes: int = 25 * 1024 * 1024
    clamav_host: str = ""
    clamav_port: int = 3310
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    gemini_concurrency: int = Field(default=2, ge=1, le=8)

    @model_validator(mode="after")
    def production_settings(self) -> Self:
        if self.app_environment != "production":
            return self
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("Production requires a JWT secret of at least 32 characters.")
        if len(self.postgres_password.get_secret_value()) < 24:
            raise ValueError("Production requires a database password of at least 24 characters.")
        if not self.cookie_secure or not self.auth_require_email_verification:
            raise ValueError("Production requires secure cookies and email verification.")
        for origin in [self.public_web_url, *self.cors_origins]:
            parsed = urlsplit(origin)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
            ):
                raise ValueError("Production requires explicit HTTPS origins.")
        if self.public_web_url not in self.cors_origins:
            raise ValueError("Production must allow its public HTTPS origin.")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
