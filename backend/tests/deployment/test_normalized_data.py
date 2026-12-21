from decimal import Decimal
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.extraction.models import ExtractedField
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.validation.models import InvoiceLineItem


def field(value: str) -> ExtractedValue:
    return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))


def test_legacy_invoice_backfill_preserves_source_and_reviewed_decimal_lines(
    database: Engine,
) -> None:
    with database.begin() as connection:
        config = Config("alembic.ini")
        config.attributes["connection"] = connection
        config.attributes["version_table_schema"] = connection.scalar(
            text("SELECT current_schema()")
        )
        command.downgrade(config, "0009_tenant_rls")
        metadata = MetaData()
        schema = connection.scalar(text("SELECT current_schema()"))

        def legacy_insert(name: str, /, **values: object) -> None:
            table = Table(name, metadata, schema=schema, autoload_with=connection)
            connection.execute(table.insert().values(**values))

        organization_id, user_id, document_id, version_id = (uuid4() for _ in range(4))
        legacy_insert("organizations", id=organization_id, name="Legacy migration test")
        legacy_insert("users", id=user_id, email="legacy@example.com", password_hash="fixture")
        legacy_insert(
            "documents",
            id=document_id,
            organization_id=organization_id,
            title="Legacy",
            created_by=user_id,
        )
        digest = "7" * 64
        legacy_insert(
            "document_versions",
            id=version_id,
            organization_id=organization_id,
            document_id=document_id,
            number=1,
            original_name="legacy.pdf",
            mime_type="application/pdf",
            content_sha256=digest,
            size=10,
            storage_key=uuid4().hex,
            created_by=user_id,
        )
        fields = InvoiceFields(
            vendor_name=field("Original Vendor"),
            line_items=[LineItem(description=field("Original line"), total=field("10.00"))],
        )
        edited = InvoiceFields(
            vendor_name=field("Edited Vendor"),
            line_items=[
                LineItem(
                    description=field("Reviewed line"),
                    quantity=field("1.125"),
                    unit_price=field("INR 1,200.00"),
                    total=field("1,350.00"),
                ),
                LineItem(description=field("Raw-only line"), quantity=field("unreadable")),
            ],
        )
        legacy_insert(
            "extraction_results",
            id=uuid4(),
            organization_id=organization_id,
            document_version_id=version_id,
            document_type="invoice",
            provider="local",
            fields=fields.model_dump(mode="json"),
        )
        legacy_insert(
            "approval_workflows",
            id=uuid4(),
            organization_id=organization_id,
            document_version_id=version_id,
            edited_fields=edited.model_dump(mode="json"),
        )
        legacy_insert(
            "invoices",
            id=uuid4(),
            organization_id=organization_id,
            document_version_id=version_id,
            content_sha256=digest,
            vendor_key="editedvendor",
            invoice_key="legacy1",
            currency="INR",
            total=Decimal("1350.00"),
        )

    with database.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    with Session(database) as db:
        source = db.scalar(select(ExtractedField))
        assert source is not None
        assert source.field_name == "vendor_name" and source.value == "Original Vendor"
        assert source.evidence["snippet"] == "Original Vendor"
        lines = list(db.scalars(select(InvoiceLineItem).order_by(InvoiceLineItem.position)))
        assert [line.description for line in lines] == ["Reviewed line", "Raw-only line"]
        assert lines[0].quantity == Decimal("1.125")
        assert lines[0].unit_price == Decimal("1200.00")
        assert lines[0].line_total == Decimal("1350.00")
        assert lines[1].quantity is None
        assert lines[1].source["quantity"]["value"] == "unreadable"
