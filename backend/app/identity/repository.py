from collections.abc import Iterator
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Connection, Engine, create_engine, event, select, text
from sqlalchemy.orm import Session

from app.identity.models import Membership, RolePermission, User
from app.settings import Settings


@lru_cache(maxsize=1)
def engine() -> Engine:
    return create_engine(Settings().database_url, pool_pre_ping=True, hide_parameters=True)


def get_db() -> Iterator[Session]:
    with Session(engine()) as session:
        yield session


def user_for_email(db: Session, email: str, *, lock: bool = False) -> User | None:
    statement = select(User).where(User.email == email)
    return db.scalar(statement.with_for_update() if lock else statement)


def membership_for(
    db: Session, organization_id: UUID, user_id: UUID, *, lock: bool = False
) -> Membership | None:
    return db.get(Membership, (organization_id, user_id), with_for_update=lock)


def role_allows(db: Session, membership: Membership, permission: str) -> bool:
    return db.get(RolePermission, (membership.role_name, permission)) is not None


_TENANT = text("SELECT set_config('documind.organization_id', :organization_id, true)")


@event.listens_for(Session, "after_begin")
def set_tenant_on_transaction(
    session: Session, transaction: object, connection: Connection
) -> None:
    tenant = session.info.get("organization_id")
    if isinstance(tenant, str):
        connection.execute(_TENANT, {"organization_id": tenant})


def scope_tenant(session: Session, organization_id: UUID) -> None:
    tenant = str(organization_id)
    session.info["organization_id"] = tenant
    session.execute(_TENANT, {"organization_id": tenant})
