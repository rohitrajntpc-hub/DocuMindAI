"""Normalize extraction fields and invoice amounts with a legacy JSON backfill."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010_normalized_invoice"
down_revision = "0009_tenant_rls"
branch_labels = None
depends_on = None

MONEY_PATTERN = (
    r"^-?([0-9]+|[0-9]{1,3}(,[0-9]{3})+|[0-9]{1,2}(,[0-9]{2})*,[0-9]{3})(\.[0-9]{1,2})?$"
)


def money(column: str) -> str:
    numeric = f"replace({column}, ',', '')::numeric"
    return f"""
        CASE WHEN {column} ~ '{MONEY_PATTERN}' THEN
            CASE WHEN abs({numeric}) <= 9999999999999999.99 THEN {numeric} END
        END
    """


def upgrade() -> None:
    op.create_table(
        "extracted_fields",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("field_name", sa.String(64), nullable=False),
        sa.Column("value", sa.String(250), nullable=False),
        sa.Column("evidence", JSONB(), nullable=False),
        sa.UniqueConstraint("organization_id", "document_version_id", "field_name"),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["extraction_results.organization_id", "extraction_results.document_version_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "invoice_line_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("invoice_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(250)),
        sa.Column("quantity", sa.Numeric(18, 6)),
        sa.Column("unit_price", sa.Numeric(18, 2)),
        sa.Column("line_total", sa.Numeric(18, 2)),
        sa.Column("source", JSONB(), nullable=False),
        sa.UniqueConstraint("organization_id", "invoice_id", "position"),
        sa.ForeignKeyConstraint(
            ["invoice_id", "organization_id"],
            ["invoices.id", "invoices.organization_id"],
            ondelete="CASCADE",
        ),
    )
    op.execute("""
        INSERT INTO extracted_fields
            (id, organization_id, document_version_id, field_name, value, evidence)
        SELECT gen_random_uuid(), r.organization_id, r.document_version_id,
               f.key, f.data->>'value', f.data->'evidence'
        FROM extraction_results r
        CROSS JOIN LATERAL jsonb_each(r.fields) AS f(key, data)
        WHERE f.key <> 'line_items'
          AND jsonb_typeof(f.data->'value') = 'string'
          AND jsonb_typeof(f.data->'evidence') = 'object'
    """)
    op.execute(f"""
        WITH selected AS (
            SELECT i.organization_id, i.id invoice_id,
                   coalesce(w.edited_fields, r.fields)->'line_items' AS items
            FROM invoices i
            LEFT JOIN approval_workflows w
              ON w.organization_id = i.organization_id
             AND w.document_version_id = i.document_version_id
            LEFT JOIN extraction_results r
              ON r.organization_id = i.organization_id
             AND r.document_version_id = i.document_version_id
        ), source_rows AS (
            SELECT s.organization_id, s.invoice_id, l.position, l.data,
                   btrim(l.data->'quantity'->>'value') AS quantity,
                   regexp_replace(btrim(l.data->'unit_price'->>'value'),
                     '^(INR|USD|EUR|GBP|₹|[$]|€|£)[[:space:]]*', '', 'i') AS unit_price,
                   regexp_replace(btrim(l.data->'total'->>'value'),
                     '^(INR|USD|EUR|GBP|₹|[$]|€|£)[[:space:]]*', '', 'i') AS line_total
            FROM selected s
            CROSS JOIN LATERAL jsonb_array_elements(
                CASE WHEN jsonb_typeof(s.items) = 'array' THEN s.items ELSE '[]'::jsonb END
            ) WITH ORDINALITY AS l(data, position)
            WHERE jsonb_typeof(l.data) = 'object'
        )
        INSERT INTO invoice_line_items
            (id, organization_id, invoice_id, position,
             description, quantity, unit_price, line_total, source)
        SELECT gen_random_uuid(), organization_id, invoice_id, position,
               nullif(btrim(data->'description'->>'value'), ''),
               CASE WHEN quantity ~ '^[0-9]{{1,12}}([.][0-9]{{1,6}})?$' THEN quantity::numeric END,
               {money("unit_price")},
               {money("line_total")},
               data
        FROM source_rows
    """)
    tenant = "organization_id = nullif(current_setting('documind.organization_id', true), '')::uuid"
    for table in ("extracted_fields", "invoice_line_items"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING ({tenant})
            WITH CHECK ({tenant})
        """)


def downgrade() -> None:
    op.drop_table("invoice_line_items")
    op.drop_table("extracted_fields")
