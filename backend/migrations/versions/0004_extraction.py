"""Create tenant extraction jobs, results, and external AI consent."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004_extraction"
down_revision = "0003_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "external_ai_enabled",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.execute("INSERT INTO permissions (name) VALUES ('organization:settings')")
    op.execute("INSERT INTO role_permissions VALUES ('org_admin', 'organization:settings')")
    op.create_unique_constraint(
        "uq_document_version_tenant", "document_versions", ["id", "organization_id"]
    )
    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(32), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "available_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("last_dispatched_at", sa.DateTime(timezone=True)),
        sa.Column("error_code", sa.String(64)),
        sa.Column("lease_id", sa.Uuid()),
        sa.UniqueConstraint("organization_id", "document_version_id"),
        sa.ForeignKeyConstraint(
            ["document_version_id", "organization_id"],
            ["document_versions.id", "document_versions.organization_id"],
        ),
    )
    op.create_index("ix_processing_jobs_organization_id", "processing_jobs", ["organization_id"])
    op.create_index("ix_processing_jobs_status", "processing_jobs", ["status"])
    op.create_table(
        "extraction_results",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", sa.String(32), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("fields", JSONB(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "document_version_id"),
        sa.ForeignKeyConstraint(
            ["document_version_id", "organization_id"],
            ["document_versions.id", "document_versions.organization_id"],
        ),
    )
    op.create_index(
        "ix_extraction_results_organization_id", "extraction_results", ["organization_id"]
    )
    op.execute("""
        INSERT INTO processing_jobs (id, organization_id, document_version_id)
        SELECT DISTINCT ON (d.id) gen_random_uuid(), d.organization_id, v.id
        FROM documents d
        JOIN document_versions v ON v.document_id = d.id AND v.organization_id = d.organization_id
        WHERE d.status = 'uploaded' AND d.deleted_at IS NULL
        ORDER BY d.id, v.number DESC
    """)
    op.execute("""
        UPDATE documents d SET status = 'queued'
        WHERE d.status = 'uploaded' AND EXISTS (
            SELECT 1 FROM processing_jobs p JOIN document_versions v ON v.id = p.document_version_id
            WHERE v.document_id = d.id AND v.organization_id = d.organization_id
        )
    """)


def downgrade() -> None:
    op.drop_table("extraction_results")
    op.drop_table("processing_jobs")
    op.drop_constraint("uq_document_version_tenant", "document_versions", type_="unique")
    op.execute("DELETE FROM role_permissions WHERE permission_name = 'organization:settings'")
    op.execute("DELETE FROM permissions WHERE name = 'organization:settings'")
    op.drop_column("organizations", "external_ai_enabled")
