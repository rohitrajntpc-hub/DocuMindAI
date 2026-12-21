from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields
from app.identity import security
from app.identity.models import LoginSession, Membership, Organization, User
from app.settings import Settings
from app.validation.models import InvoiceRecord


def field(value: str, confidence: float = 0.9) -> ExtractedValue:
    return ExtractedValue(
        value=value, evidence=Evidence(page=1, snippet=value, confidence=confidence)
    )


def invoice(**changes: str | None) -> InvoiceFields:
    base = {
        "vendor_name": "Synthetic Supplies",
        "invoice_number": "QA-101",
        "invoice_date": "2026-01-01",
        "subtotal": "50.00",
        "tax_amount": "5.00",
        "total": "55.00",
        "currency": "INR",
    }
    return InvoiceFields.model_validate(
        {
            name: field(value) if value is not None else None
            for name, value in (base | changes).items()
        }
    )


def seed_org(db: Session, label: str = "Synthetic org") -> Organization:
    org = Organization(name=label)
    db.add(org)
    db.flush()
    return org


def identity(
    db: Session, org: Organization, settings: Settings, role: str = "org_admin"
) -> tuple[User, dict[str, str]]:
    actor = User(
        email=f"{uuid4().hex}@example.com",
        password_hash="unused",
        verified=True,
        super_admin=role == "super_admin",
    )
    db.add(actor)
    db.flush()
    if role not in {"super_admin", "outsider"}:
        db.add(Membership(organization_id=org.id, user_id=actor.id, role_name=role))
    login = LoginSession(user_id=actor.id, expires_at=security.utcnow() + timedelta(hours=1))
    db.add(login)
    db.flush()
    token = security.encode_access(actor.id, login.id, settings)
    return actor, {"Authorization": f"Bearer {token}"}


def seed_doc(
    db: Session,
    org: UUID,
    user: UUID,
    *,
    title: str = "Synthetic invoice.pdf",
    status: str = "confirmed",
    amount: str | None = "55.00",
    currency: str = "INR",
    number: str = "qa101",
    digest: str | None = None,
    date_value: date | None = date(2026, 1, 1),
) -> tuple[Document, DocumentVersion, InvoiceRecord]:
    doc = Document(organization_id=org, title=title, status=status, created_by=user)
    db.add(doc)
    db.flush()
    version = DocumentVersion(
        organization_id=org,
        document_id=doc.id,
        number=1,
        original_name=title,
        mime_type="application/pdf",
        content_sha256=digest or uuid4().hex * 2,
        size=32,
        storage_key=uuid4().hex,
        created_by=user,
    )
    db.add(version)
    db.flush()
    record = InvoiceRecord(
        organization_id=org,
        document_version_id=version.id,
        vendor_key="syntheticsupplies",
        invoice_key=number,
        content_sha256=version.content_sha256,
        invoice_date=date_value,
        total=Decimal(amount) if amount is not None else None,
        currency=currency,
    )
    db.add(record)
    db.flush()
    return doc, version, record
