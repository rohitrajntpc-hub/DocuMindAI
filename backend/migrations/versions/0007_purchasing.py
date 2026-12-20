"""Create organization vendor, purchase order, and goods receipt records."""

import sqlalchemy as sa
from alembic import op

revision = "0007_purchasing"
down_revision = "0006_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("INSERT INTO permissions (name) VALUES ('purchasing:write')")
    op.execute("""
        INSERT INTO role_permissions VALUES
        ('org_admin', 'purchasing:write'), ('finance_manager', 'purchasing:write')
    """)
    op.create_table(
        "vendors",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("gstin", sa.String(15)),
        sa.UniqueConstraint("organization_id", "name"),
        sa.UniqueConstraint("id", "organization_id"),
    )
    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("vendor_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.String(64), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.UniqueConstraint("organization_id", "number"),
        sa.UniqueConstraint("id", "organization_id"),
        sa.ForeignKeyConstraint(
            ["vendor_id", "organization_id"], ["vendors.id", "vendors.organization_id"]
        ),
    )
    op.create_table(
        "purchase_order_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("purchase_order_id", sa.Uuid(), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(250), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(18, 2), nullable=False),
        sa.Column("tax", sa.Numeric(18, 2), nullable=False),
        sa.UniqueConstraint("purchase_order_id", "line_number"),
        sa.UniqueConstraint("id", "organization_id"),
        sa.ForeignKeyConstraint(
            ["purchase_order_id", "organization_id"],
            ["purchase_orders.id", "purchase_orders.organization_id"],
        ),
    )
    op.create_table(
        "goods_receipts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("reference", sa.String(64), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.UniqueConstraint("organization_id", "order_item_id", "reference"),
        sa.ForeignKeyConstraint(
            ["order_item_id", "organization_id"],
            ["purchase_order_items.id", "purchase_order_items.organization_id"],
        ),
    )
    for table in ("vendors", "purchase_orders", "purchase_order_items", "goods_receipts"):
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])


def downgrade() -> None:
    for table in ("goods_receipts", "purchase_order_items", "purchase_orders", "vendors"):
        op.drop_table(table)
    op.execute("DELETE FROM role_permissions WHERE permission_name = 'purchasing:write'")
    op.execute("DELETE FROM permissions WHERE name = 'purchasing:write'")
