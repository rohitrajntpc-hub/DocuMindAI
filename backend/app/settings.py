from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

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
