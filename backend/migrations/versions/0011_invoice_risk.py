"""Persist explainable invoice risk assessments."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0011_invoice_risk"
down_revision = "0010_normalized_invoice"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("risk_level", sa.String(8)))
    op.add_column("invoices", sa.Column("risk_reasons", JSONB()))
    op.create_check_constraint(
        "ck_invoices_risk_level", "invoices", "risk_level IN ('low', 'medium', 'high')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_invoices_risk_level", "invoices", type_="check")
    op.drop_column("invoices", "risk_reasons")
    op.drop_column("invoices", "risk_level")
