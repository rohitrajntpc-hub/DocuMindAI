from collections.abc import Iterator
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.identity import api, email, repository
from app.main import app
from app.settings import Settings


@pytest.fixture
def database() -> Iterator[Engine]:
    url = Settings().database_url
    admin = create_engine(url)
    schema = f"test_auth_{uuid4().hex}"
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema},public"})
    try:
        with engine.begin() as connection:
            alembic = Config("alembic.ini")
            alembic.attributes["connection"] = connection
            alembic.attributes["version_table_schema"] = schema
            command.stamp(alembic, "0001_pg_trgm")
            command.upgrade(alembic, "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def settings() -> Settings:
    return Settings(
        jwt_secret=SecretStr(token_urlsafe(48)), cookie_secure=False, auth_rate_limit=2000
    )


@pytest.fixture
def deliveries(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    messages: dict[tuple[str, str], str] = {}

    def capture(config: Settings, recipient: str, purpose: str, token: str) -> None:
        messages[recipient.casefold(), purpose] = token

    monkeypatch.setattr(email, "deliver", capture)
    return messages


@pytest.fixture
def client(database: Engine, settings: Settings, deliveries: dict) -> Iterator[TestClient]:
    def session() -> Iterator[Session]:
        with Session(database) as db:
            yield db

    app.dependency_overrides[repository.get_db] = session
    app.dependency_overrides[api.config] = lambda: settings
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
