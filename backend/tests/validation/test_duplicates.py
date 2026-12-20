from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields
from app.identity.models import Organization, User
from app.validation.models import DuplicateMatch
from app.validation.service import validate_version


def test_exact_and_potential_duplicates_are_tenant_scoped(database: Engine) -> None:
    def field(value: str) -> ExtractedValue:
        return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))

    with Session(database, expire_on_commit=False) as db:
        first_org = Organization(name="First")
        second_org = Organization(name="Second")
        user = User(email="dup-test@example.com", password_hash="test")
        db.add_all([first_org, second_org, user])
        db.flush()

        def invoice(org: Organization, invoice_number: str, digest: str) -> None:
            doc = Document(organization_id=org.id, title="Invoice", created_by=user.id)
            db.add(doc)
            db.flush()
            version = DocumentVersion(
                organization_id=org.id,
                document_id=doc.id,
                number=1,
                original_name="invoice.pdf",
                mime_type="application/pdf",
                content_sha256=digest,
                size=200,
                storage_key=uuid4().hex,
                created_by=user.id,
            )
            db.add(version)
            db.flush()
            row = validate_version(
                db,
                org.id,
                version,
                InvoiceFields(
                    vendor_name=field("Example Supplies"),
                    invoice_number=field(invoice_number),
                    invoice_date=field("2026-01-15"),
                    total=field("10.00"),
                    currency=field("INR"),
                ),
            )
            assert row.total == Decimal("10.00")
            assert row.invoice_date == date(2026, 1, 15)

        invoice(first_org, "INV-ABCDEF1234", "a" * 64)
        invoice(second_org, "INV-ABCDEF1234", "a" * 64)
        assert db.scalar(select(DuplicateMatch)) is None
        invoice(first_org, "INV-ABCDEF1234", "a" * 64)
        invoice(first_org, "INV-ABCDEF1235", "b" * 64)
        db.flush()
        matches = list(db.scalars(select(DuplicateMatch)))
        assert all(match.organization_id == first_org.id for match in matches)
        assert {match.confidence for match in matches} == {Decimal("1.000"), Decimal("0.750")}
