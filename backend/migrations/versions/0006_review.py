"""Create tenant review and approval history."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_review"
down_revision = "0005_validation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("document_versions_storage_key_key", "document_versions", type_="unique")
    op.create_table(
        "approval_workflows",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(24), server_default="pending", nullable=False),
        sa.Column("edited_fields", JSONB()),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "document_version_id"),
        sa.UniqueConstraint("id", "organization_id"),
        sa.ForeignKeyConstraint(
            ["document_version_id", "organization_id"],
            ["document_versions.id", "document_versions.organization_id"],
        ),
    )
    op.create_index(
        "ix_approval_workflows_organization_id", "approval_workflows", ["organization_id"]
    )
    op.create_table(
        "approval_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("message", sa.Text()),
        sa.Column("change", JSONB()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["workflow_id", "organization_id"],
            ["approval_workflows.id", "approval_workflows.organization_id"],
        ),
    )
    op.create_index("ix_approval_actions_organization_id", "approval_actions", ["organization_id"])
    op.execute("""
        CREATE TRIGGER approval_actions_append_only
        BEFORE UPDATE OR DELETE OR TRUNCATE ON approval_actions
        FOR EACH STATEMENT EXECUTE FUNCTION deny_audit_write()
    """)


def downgrade() -> None:
    op.drop_table("approval_actions")
    op.drop_table("approval_workflows")
    op.create_unique_constraint(
        "document_versions_storage_key_key", "document_versions", ["storage_key"]
    )
