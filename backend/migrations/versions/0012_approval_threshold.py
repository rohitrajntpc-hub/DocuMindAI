"""Configure tenant invoice approval thresholds and persist submitted routing."""

import sqlalchemy as sa
from alembic import op

revision = "0012_approval_threshold"
down_revision = "0011_invoice_risk"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("organizations", sa.Column("approval_threshold", sa.Numeric(18, 2)))
    op.add_column(
        "organizations",
        sa.Column("approval_currency", sa.String(3), nullable=False, server_default="INR"),
    )
    op.create_check_constraint(
        "ck_organizations_approval_threshold", "organizations", "approval_threshold >= 0"
    )
    op.add_column(
        "approval_workflows",
        sa.Column(
            "finance_approval_required", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("approval_workflows", "finance_approval_required")
    op.drop_constraint("ck_organizations_approval_threshold", "organizations", type_="check")
    op.drop_column("organizations", "approval_currency")
    op.drop_column("organizations", "approval_threshold")
