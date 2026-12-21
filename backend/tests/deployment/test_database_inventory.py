from sqlalchemy import inspect
from sqlalchemy.engine import Engine

REQUIRED = {
    "organizations",
    "users",
    "organization_members",
    "roles",
    "permissions",
    "vendors",
    "documents",
    "document_versions",
    "processing_jobs",
    "extraction_results",
    "extracted_fields",
    "invoices",
    "invoice_line_items",
    "purchase_orders",
    "purchase_order_items",
    "goods_receipts",
    "duplicate_matches",
    "validation_issues",
    "approval_workflows",
    "approval_actions",
    "audit_logs",
    "notifications",
}
SUPPORT = {
    "alembic_version",
    "role_permissions",
    "login_sessions",
    "refresh_tokens",
    "email_tokens",
}


def test_migrated_inventory_matches_original_table_list(database: Engine) -> None:
    with database.connect() as connection:
        schema = connection.exec_driver_sql("SELECT current_schema()").scalar_one()
        tables = set(inspect(connection).get_table_names(schema=schema))
    assert len(REQUIRED) == 22
    assert tables - SUPPORT == REQUIRED
    assert len(tables) == 27
