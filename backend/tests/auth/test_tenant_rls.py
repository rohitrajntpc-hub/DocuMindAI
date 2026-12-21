from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.models import Organization, User


def test_rls_filters_docs_for_nonowner(database: Engine) -> None:
    with Session(database, expire_on_commit=False) as db:
        first = Organization(name="Protected one")
        second = Organization(name="Protected two")
        user = User(email="rls-fixture@example.com", password_hash="test")
        db.add_all([first, second, user])
        db.flush()
        db.add_all(
            [
                Document(title="Visible", organization_id=first.id, created_by=user.id),
                Document(title="Hidden", organization_id=second.id, created_by=user.id),
            ]
        )
        db.commit()
    name = f"documind_test_{uuid4().hex}"
    with database.connect() as connection:
        transaction = connection.begin()
        try:
            schema = connection.scalar(text("SELECT current_schema()"))
            assert schema and schema.startswith("test_auth_") and schema.replace("_", "").isalnum()
            connection.execute(text(f'CREATE ROLE "{name}" NOLOGIN'))
            connection.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{name}"'))
            connection.execute(text(f'GRANT SELECT ON "{schema}".documents TO "{name}"'))
            connection.execute(text(f'SET LOCAL ROLE "{name}"'))
            assert list(connection.scalars(text("SELECT title FROM documents"))) == []
            connection.execute(
                text("SELECT set_config('documind.organization_id', :tenant, true)"),
                {"tenant": str(first.id)},
            )
            assert list(connection.scalars(text("SELECT title FROM documents"))) == ["Visible"]
        finally:
            transaction.rollback()
