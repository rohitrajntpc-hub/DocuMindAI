"""Persist deterministic invoice findings and document similarity matches."""

import sqlalchemy as sa
from alembic import op

revision = "0005_validation"
down_revision = "0004_extraction"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "validation_locale",
            sa.String(8),
            server_default="IN",
            nullable=False,
        ),
    )
    op.create_table(
        "invoices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("vendor_key", sa.String(250), nullable=False),
        sa.Column("invoice_key", sa.String(250), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("total", sa.Numeric(18, 2)),
        sa.Column("invoice_date", sa.Date()),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.UniqueConstraint("organization_id", "document_version_id"),
        sa.UniqueConstraint("id", "organization_id"),
        sa.ForeignKeyConstraint(
            ["document_version_id", "organization_id"],
            ["document_versions.id", "document_versions.organization_id"],
        ),
    )
    op.create_index("ix_invoices_organization_id", "invoices", ["organization_id"])
    op.create_index("ix_invoices_tenant_digest", "invoices", ["organization_id", "content_sha256"])
    op.create_index(
        "ix_invoices_tenant_vendor", "invoices", ["organization_id", "vendor_key", "invoice_date"]
    )
    op.execute(
        "CREATE INDEX ix_invoices_number_trgm ON invoices USING gin (invoice_key gin_trgm_ops)"
    )
    op.create_table(
        "validation_issues",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("field", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(250), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.ForeignKeyConstraint(
            ["invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
    )
    op.create_index(
        "ix_validation_issues_organization_id", "validation_issues", ["organization_id"]
    )
    op.create_table(
        "duplicate_matches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("matched_invoice_id", sa.Uuid(), nullable=False),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=False),
        sa.Column("reason", sa.String(250), nullable=False),
        sa.UniqueConstraint("invoice_id", "matched_invoice_id"),
        sa.ForeignKeyConstraint(
            ["invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
        sa.ForeignKeyConstraint(
            ["matched_invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
    )
    op.create_index(
        "ix_duplicate_matches_organization_id", "duplicate_matches", ["organization_id"]
    )


def downgrade() -> None:
    for table in ("duplicate_matches", "validation_issues", "invoices"):
        op.drop_table(table)
    op.drop_column("organizations", "validation_locale")
