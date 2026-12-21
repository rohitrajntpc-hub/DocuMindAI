import os
from typing import Any, cast

from psycopg import ClientCursor, sql
from psycopg import Connection as PgConnection
from sqlalchemy import Connection, create_engine

from app.settings import Settings


def provision(connection: Connection, role: str, password: str, schema: str = "public") -> None:
    if not role or len(role.encode()) > 63 or not password:
        raise ValueError("Set a valid API database role and a nonempty password")
    driver = cast(PgConnection[Any], connection.connection.driver_connection)
    with ClientCursor(driver) as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(81428530)")
        cursor.execute(
            """
            SELECT r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolcreatedb
                   OR r.rolreplication
                   OR EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
                   OR EXISTS (
                       SELECT FROM pg_class WHERE relowner = r.oid
                   )
            FROM pg_roles AS r
            WHERE r.rolname = %s
            """,
            (role,),
        )
        existing = cursor.fetchone()
        if existing and existing[0]:
            raise ValueError("The API database role already exists with elevated privileges")
        role_name = sql.Identifier(role)
        action = sql.SQL("ALTER") if existing else sql.SQL("CREATE")
        cursor.execute(
            sql.SQL(
                "{} ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE"
                " NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD %s"
            ).format(action, role_name),
            (password,),
        )
        cursor.execute("SELECT current_database()")
        database = cursor.fetchone()
        assert database is not None
        cursor.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database[0]), role_name
            )
        )
        cursor.execute(
            sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(schema), role_name)
        )
        cursor.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = %s AND tablename <> %s",
            (schema, "alembic_version"),
        )
        tables = [sql.Identifier(schema, row[0]) for row in cursor.fetchall()]
        if tables:
            cursor.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {} TO {}").format(
                    sql.SQL(", ").join(tables), role_name
                )
            )


def main() -> None:
    role = os.environ["BACKEND_POSTGRES_USER"]
    password = os.environ["BACKEND_POSTGRES_PASSWORD"]
    engine = create_engine(Settings().database_url, hide_parameters=True)
    try:
        with engine.begin() as connection:
            provision(connection, role, password)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
