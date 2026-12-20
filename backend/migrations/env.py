from alembic import context
from sqlalchemy import create_engine, pool

from app.documents import models as document_models  # noqa: F401
from app.extraction import models as extraction_models  # noqa: F401
from app.purchasing.models import Vendor
from app.review import models as review_models  # noqa: F401
from app.settings import Settings
from app.validation import models as validation_models  # noqa: F401


def run_migrations() -> None:
    url = Settings().database_url
    if context.is_offline_mode():
        context.configure(url=url, target_metadata=Vendor.metadata, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return

    provided_connection = context.config.attributes.get("connection")
    if provided_connection is not None:
        context.configure(
            connection=provided_connection,
            target_metadata=Vendor.metadata,
            version_table_schema=context.config.attributes.get("version_table_schema"),
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Vendor.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
