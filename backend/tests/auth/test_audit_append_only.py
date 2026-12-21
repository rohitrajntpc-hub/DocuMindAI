import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError
from test_identity import verified


def test_audit_table_rejects_update_delete_and_truncate(
    client: TestClient, deliveries: dict, database: Engine
) -> None:
    verified(client, deliveries)
    with database.connect() as connection:
        count = connection.scalar(text("SELECT count(*) FROM audit_logs"))
    assert count
    for mutation in (
        "UPDATE audit_logs SET action = 'changed'",
        "DELETE FROM audit_logs",
        "TRUNCATE audit_logs",
    ):
        with (
            pytest.raises(DBAPIError, match="Audit entries are append-only"),
            database.begin() as connection,
        ):
            connection.execute(text(mutation))
    with database.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM audit_logs")) == count
