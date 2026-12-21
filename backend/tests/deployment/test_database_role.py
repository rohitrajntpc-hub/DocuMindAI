from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.models import Organization, User
from app.identity.repository import scope_tenant


def test_api_login_enforces_rls_even_for_an_unfiltered_query(database: Engine) -> None:
    from scripts.provision_api_role import provision

    role = f"test_api_{uuid4().hex}"
    password = uuid4().hex
    with Session(database, expire_on_commit=False) as db:
        first = Organization(name="First")
        second = Organization(name="Second")
        user = User(email="rls@example.com", password_hash="unused")
        db.add_all([first, second, user])
        db.flush()
        db.add_all(
            [
                Document(organization_id=first.id, title="First document", created_by=user.id),
                Document(organization_id=second.id, title="Second document", created_by=user.id),
            ]
        )
        db.commit()
    with database.begin() as connection:
        schema = connection.scalar(text("SELECT current_schema()"))
        assert schema is not None
        provision(connection, role, password, schema)
        provision(connection, role, password, schema)

    restricted = create_engine(
        database.url.set(username=role, password=password),
        connect_args={"options": f"-csearch_path={schema},public"},
        pool_size=1,
        max_overflow=0,
    )
    try:
        with Session(restricted) as db:
            session_role = db.execute(
                text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
            ).one()
            assert tuple(session_role) == (False, False)
            statement = text("SELECT organization_id FROM documents")
            assert db.scalars(statement).all() == []
            scope_tenant(db, first.id)
            assert db.scalars(statement).all() == [first.id]
            db.commit()
            assert db.scalars(statement).all() == [first.id]
        with Session(restricted) as db:
            assert db.scalars(text("SELECT organization_id FROM documents")).all() == []
    finally:
        restricted.dispose()
        with database.begin() as connection:
            connection.execute(text(f"DROP OWNED BY {role}"))
            connection.execute(text(f"DROP ROLE {role}"))
