"""Create organization identity, sessions, and audit records."""

import sqlalchemy as sa
from alembic import op

revision = "0002_identity"
down_revision = "0001_pg_trgm"
branch_labels = None
depends_on = None

ROLES = {
    "org_admin": (
        "organization:read",
        "members:write",
        "documents:read",
        "documents:write",
        "documents:delete",
        "documents:approve",
    ),
    "finance_manager": ("organization:read", "documents:read", "documents:approve"),
    "accountant": ("organization:read", "documents:read", "documents:write"),
    "viewer": ("organization:read", "documents:read"),
}


def created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("super_admin", sa.Boolean(), server_default=sa.false(), nullable=False),
        created_at(),
    )
    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        created_at(),
    )
    roles = op.create_table("roles", sa.Column("name", sa.String(32), primary_key=True))
    permissions = op.create_table("permissions", sa.Column("name", sa.String(64), primary_key=True))
    grants = op.create_table(
        "role_permissions",
        sa.Column("role_name", sa.String(32), sa.ForeignKey("roles.name"), primary_key=True),
        sa.Column(
            "permission_name", sa.String(64), sa.ForeignKey("permissions.name"), primary_key=True
        ),
    )
    op.bulk_insert(roles, [{"name": role} for role in ROLES])
    op.bulk_insert(
        permissions,
        [
            {"name": permission}
            for permission in sorted({value for values in ROLES.values() for value in values})
        ],
    )
    op.bulk_insert(
        grants,
        [
            {"role_name": role, "permission_name": permission}
            for role, permissions_for_role in ROLES.items()
            for permission in permissions_for_role
        ],
    )
    op.create_table(
        "organization_members",
        sa.Column(
            "organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), primary_key=True
        ),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role_name", sa.String(32), sa.ForeignKey("roles.name"), nullable=False),
    )
    op.create_index("ix_organization_members_user_id", "organization_members", ["user_id"])
    op.create_table(
        "login_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_table(
        "refresh_tokens",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("login_sessions.id"), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_refresh_tokens_session_id", "refresh_tokens", ["session_id"])
    op.create_table(
        "email_tokens",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_email_tokens_user_id", "email_tokens", ["user_id"])
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id")),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_id", sa.Uuid()),
        created_at(),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_organization_id", "audit_logs", ["organization_id"])
    op.execute("""
        CREATE FUNCTION deny_audit_write() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Audit entries are append-only';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs
        FOR EACH STATEMENT EXECUTE FUNCTION deny_audit_write()
    """)


def downgrade() -> None:
    for table in (
        "audit_logs",
        "email_tokens",
        "refresh_tokens",
        "login_sessions",
        "organization_members",
        "role_permissions",
        "permissions",
        "roles",
        "organizations",
        "users",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION deny_audit_write()")
