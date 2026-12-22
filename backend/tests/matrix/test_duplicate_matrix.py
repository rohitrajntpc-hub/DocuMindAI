from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from matrix_support import identity, seed_doc, seed_org
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.models import DocumentVersion
from app.extraction.models import ExtractionResult
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields
from app.identity.security import utcnow
from app.validation.invoice import normalize
from app.validation.models import DuplicateMatch
from app.validation.service import detect, validate_version

pytestmark = [pytest.mark.duplicate_matrix, pytest.mark.financial, pytest.mark.edge]
HASH = "Identical document content"
EXACT = "Same vendor, invoice number, date and amount"
POTENTIAL = "Similar invoice number and matching vendor and amount within seven days"


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        ("hash-alone", HASH),
        ("renamed-upload", HASH),
        ("case-and-hyphen", EXACT),
        ("spaces-and-slash", EXACT),
        ("only-numeric-suffix", None),
        ("near-number", POTENTIAL),
        ("seven-after", POTENTIAL),
        ("seven-before", POTENTIAL),
        ("eight-after", None),
        ("eight-before", None),
        ("cent-difference", None),
        ("currency", None),
        ("vendor", None),
        ("foreign-org", None),
        ("same-document", None),
        ("superseded", None),
        ("soft-deleted", None),
        ("missing-date", None),
        ("missing-number", None),
    ],
)
def test_duplicate_candidate_matrix_persists_verifiable_scope_reason_and_confidence(
    database, settings, scenario, expected
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        prior_org = seed_org(db) if scenario == "foreign-org" else org
        prior_doc, prior_version, prior = seed_doc(db, prior_org.id, user.id, title="Previous.pdf")
        doc, version, current = seed_doc(db, org.id, user.id, title="Incoming.pdf")
        prior.invoice_key = current.invoice_key = normalize("INV-2026-00012345")
        if scenario in {
            "hash-alone",
            "renamed-upload",
            "foreign-org",
            "same-document",
            "superseded",
            "soft-deleted",
        }:
            prior.content_sha256 = current.content_sha256
        if scenario == "hash-alone":
            prior.invoice_date = None
            prior.invoice_key = ""
            prior.total = Decimal("10000")
        if scenario == "case-and-hyphen":
            prior.invoice_key = normalize("inv202600012345")
        if scenario == "spaces-and-slash":
            prior.invoice_key = normalize("INV / 2026 / 00012345")
        if scenario == "only-numeric-suffix":
            prior.invoice_key = "12345"
        if scenario == "near-number":
            prior.invoice_key = normalize("INV-2026-00012346")
        if scenario in {"seven-after", "seven-before", "eight-after", "eight-before"}:
            days = 7 if scenario.startswith("seven") else 8
            prior.invoice_date = current.invoice_date + timedelta(
                days=days if scenario.endswith("after") else -days
            )
        if scenario == "cent-difference":
            prior.total = current.total + Decimal("0.01")
        if scenario == "currency":
            prior.currency = "USD"
        if scenario == "vendor":
            prior.vendor_key = "differentvendor"
        if scenario == "same-document":
            version.number = 2
            db.flush()
            prior_version.document_id = doc.id
        if scenario == "superseded":
            db.add(
                DocumentVersion(
                    organization_id=org.id,
                    document_id=prior_doc.id,
                    number=2,
                    original_name="Replacement.pdf",
                    mime_type="application/pdf",
                    content_sha256="a" * 64,
                    size=60,
                    storage_key=uuid4().hex,
                    created_by=user.id,
                )
            )
        if scenario == "soft-deleted":
            prior_doc.deleted_at = utcnow()
        if scenario == "missing-date":
            prior.invoice_date = None
        if scenario == "missing-number":
            current.invoice_key = ""
        db.flush()
        confidence = detect(db, current, version)
        matches = list(
            db.scalars(select(DuplicateMatch).where(DuplicateMatch.invoice_id == current.id))
        )
        if expected is None:
            assert confidence is None and matches == []
        else:
            assert len(matches) == 1
            assert matches[0].matched_invoice_id == prior.id
            assert matches[0].organization_id == org.id and matches[0].reason == expected
            assert (
                matches[0].confidence
                == confidence
                == Decimal("0.750" if expected == POTENTIAL else "1.000")
            )


def test_duplicate_reassessment_replaces_old_rows_when_invoice_changes(database, settings) -> None:
    with Session(database) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        seed_doc(db, org.id, user.id)
        _, version, incoming = seed_doc(db, org.id, user.id)
        assert detect(db, incoming, version) == Decimal("1")
        incoming.total = Decimal("500.55")
        db.flush()
        assert detect(db, incoming, version) is None
        assert db.scalars(select(DuplicateMatch)).all() == []


def test_duplicate_with_unreadable_gstin_keeps_corroborated_name_match(database, settings) -> None:
    def extracted(raw: str) -> ExtractedValue:
        return ExtractedValue(value=raw, evidence=Evidence(page=1, snippet=raw, confidence=0.8))

    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        _, previous, _ = seed_doc(db, org.id, user.id, title="Previous.pdf")
        _, incoming, _ = seed_doc(db, org.id, user.id, title="Incoming.pdf")
        previous.content_sha256 = "a" * 64
        incoming.content_sha256 = "b" * 64
        source = InvoiceFields(
            vendor_name=extracted("Fixture Trading"),
            vendor_gstin=extracted("33AAACC1206D1ZN"),
            invoice_number=extracted("POI-802"),
            invoice_date=extracted("2025-10-04"),
            total=extracted("600.00"),
            currency=extracted("INR"),
        )
        original = validate_version(db, org.id, previous, source)
        db.add(ExtractionResult(
            organization_id=org.id,
            document_version_id=previous.id,
            document_type="invoice",
            provider="local",
            fields=source.model_dump(mode="json"),
        ))
        db.flush()
        shifted = source.model_copy(update={"vendor_gstin": extracted("33AAACC12O6D1ZN")})
        current = validate_version(db, org.id, incoming, shifted)
        matches = db.scalars(
            select(DuplicateMatch).where(DuplicateMatch.invoice_id == current.id)
        ).all()
        assert [(row.matched_invoice_id, row.confidence) for row in matches] == [
            (original.id, Decimal("0.750"))
        ]
