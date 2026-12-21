"""Add organization reporting grants and user notifications."""

import sqlalchemy as sa
from alembic import op

revision = "0008_reporting"
down_revision = "0007_purchasing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("INSERT INTO permissions (name) VALUES ('reports:read')")
    op.execute(
        "INSERT INTO role_permissions VALUES "
        "('org_admin', 'reports:read'), ('finance_manager', 'reports:read')"
    )
    op.add_column(
        "users",
        sa.Column("email_notifications", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("email_sent_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "organization_id"], ["documents.id", "documents.organization_id"]
        ),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_organization_id", "notifications", ["organization_id"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_column("users", "email_notifications")
    op.execute("DELETE FROM role_permissions WHERE permission_name = 'reports:read'")
    op.execute("DELETE FROM permissions WHERE name = 'reports:read'")
