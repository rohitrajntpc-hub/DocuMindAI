"""Scope application queries through PostgreSQL tenant row policies."""

from alembic import op

revision = "0009_tenant_rls"
down_revision = "0008_reporting"
branch_labels = None
depends_on = None

TABLES = (
    "documents",
    "document_versions",
    "processing_jobs",
    "extraction_results",
    "invoices",
    "validation_issues",
    "duplicate_matches",
    "approval_workflows",
    "approval_actions",
    "vendors",
    "purchase_orders",
    "purchase_order_items",
    "goods_receipts",
)
TENANT = "organization_id = nullif(current_setting('documind.organization_id', true), '')::uuid"


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT}) WITH CHECK ({TENANT})"
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
