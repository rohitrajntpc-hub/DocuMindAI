from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, delete, func, literal, or_, select
from sqlalchemy.orm import Session, aliased

from app.documents.models import Document, DocumentVersion
from app.extraction.models import ExtractionResult
from app.extraction.schema import InvoiceFields
from app.identity.models import Organization
from app.purchasing.match import discrepancies
from app.purchasing.models import Vendor
from app.review.models import ApprovalWorkflow
from app.validation.invoice import (
    InvoiceFacts,
    Issue,
    normalize,
    parse_money,
    parse_quantity,
    valid_gstin,
    validate,
    value,
)
from app.validation.models import DuplicateMatch, InvoiceLineItem, InvoiceRecord, ValidationIssue
from app.validation.risk import assess


def active_invoices(organization_id: UUID) -> Select[tuple[InvoiceRecord]]:
    newer = aliased(DocumentVersion)
    has_newer_version = (
        select(newer.id)
        .where(
            newer.organization_id == organization_id,
            newer.document_id == DocumentVersion.document_id,
            newer.number > DocumentVersion.number,
        )
        .exists()
    )
    classification = aliased(ExtractionResult)
    unclassified = (
        select(classification.id)
        .where(
            classification.organization_id == organization_id,
            classification.document_version_id == DocumentVersion.id,
            classification.document_type.in_(("other", "unclassified")),
        )
        .exists()
    )
    return (
        select(InvoiceRecord)
        .join(DocumentVersion, InvoiceRecord.document_version_id == DocumentVersion.id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            InvoiceRecord.organization_id == organization_id,
            DocumentVersion.organization_id == organization_id,
            Document.organization_id == organization_id,
            Document.deleted_at.is_(None),
            ~has_newer_version,
            ~unclassified,
        )
    )


def shared_vendor_name(
    db: Session, candidate: InvoiceRecord, incoming: InvoiceFields, name: str
) -> bool:
    org_id = candidate.organization_id
    prior = db.scalar(
        select(ApprovalWorkflow.edited_fields).where(
            ApprovalWorkflow.organization_id == org_id,
            ApprovalWorkflow.document_version_id == candidate.document_version_id,
        )
    )
    if prior is None:
        prior = db.scalar(
            select(ExtractionResult.fields).where(
                ExtractionResult.organization_id == org_id,
                ExtractionResult.document_version_id == candidate.document_version_id,
            )
        )
    if prior is None:
        return False
    other = InvoiceFields.model_validate(prior)
    if normalize(value(other.vendor_name)) != name:
        return False
    left, right = value(incoming.vendor_gstin).upper(), value(other.vendor_gstin).upper()
    return left == right or not (valid_gstin(left) and valid_gstin(right))


def detect(
    db: Session,
    invoice: InvoiceRecord,
    version: DocumentVersion,
    fields: InvoiceFields | None = None,
) -> Decimal | None:
    candidates = active_invoices(invoice.organization_id).where(
        DocumentVersion.document_id != version.document_id
    )
    same_hash = InvoiceRecord.content_sha256 == invoice.content_sha256
    conditions: list[ColumnElement[bool]] = [same_hash]
    name = normalize(value(fields.vendor_name)) if fields is not None else ""
    if (
        name and invoice.invoice_key and invoice.total is not None
        and invoice.invoice_date and invoice.currency
    ):
        conditions.append(and_(
            InvoiceRecord.invoice_key == invoice.invoice_key,
            InvoiceRecord.invoice_date == invoice.invoice_date,
            InvoiceRecord.total == invoice.total,
            InvoiceRecord.currency == invoice.currency,
        ))
    if (
        invoice.vendor_key
        and invoice.invoice_key
        and invoice.total is not None
        and invoice.invoice_date
    ):
        conditions.append(
            and_(
                InvoiceRecord.vendor_key == invoice.vendor_key,
                InvoiceRecord.total == invoice.total,
                InvoiceRecord.currency == invoice.currency,
                InvoiceRecord.invoice_date.between(
                    invoice.invoice_date - timedelta(days=7),
                    invoice.invoice_date + timedelta(days=7),
                ),
                func.similarity(InvoiceRecord.invoice_key, invoice.invoice_key) >= 0.65,
            )
        )
    db.execute(
        delete(DuplicateMatch).where(
            DuplicateMatch.organization_id == invoice.organization_id,
            DuplicateMatch.invoice_id == invoice.id,
        )
    )
    strongest: Decimal | None = None
    for candidate in db.scalars(
        candidates.where(or_(*conditions)).order_by(same_hash.desc(), InvoiceRecord.id).limit(50)
    ):
        name_match = (
            candidate.content_sha256 != invoice.content_sha256
            and candidate.vendor_key != invoice.vendor_key
        )
        if name_match and (fields is None or not shared_vendor_name(db, candidate, fields, name)):
            continue
        exact = candidate.content_sha256 == invoice.content_sha256 or (
            not name_match
            and
            invoice.invoice_key
            and candidate.invoice_key == invoice.invoice_key
            and invoice.invoice_date == candidate.invoice_date
        )
        reason = (
            "Identical document content"
            if candidate.content_sha256 == invoice.content_sha256
            else (
                "Same vendor, invoice number, date and amount"
                if exact
                else "Matching vendor name, invoice number, date and amount with uncertain GSTIN"
                if name_match
                else "Similar invoice number and matching vendor and amount within seven days"
            )
        )
        confidence = Decimal("1.000" if exact else "0.750")
        strongest = confidence if strongest is None else max(strongest, confidence)
        db.add(
            DuplicateMatch(
                organization_id=invoice.organization_id,
                invoice_id=invoice.id,
                matched_invoice_id=candidate.id,
                confidence=confidence,
                reason=reason,
            )
        )
    return strongest


def validate_version(
    db: Session,
    organization_id: UUID,
    version: DocumentVersion,
    fields: InvoiceFields,
) -> InvoiceRecord:
    organization = db.get_one(Organization, organization_id, with_for_update=True)
    facts: InvoiceFacts = validate(fields, organization.validation_locale)
    document_type = db.scalar(
        select(ExtractionResult.document_type).where(
            ExtractionResult.organization_id == organization_id,
            ExtractionResult.document_version_id == version.id,
        )
    )
    unclassified = document_type in {"other", "unclassified"}
    gstin = value(fields.vendor_gstin).upper()
    vendor_name = normalize(value(fields.vendor_name))
    vendor = db.scalar(
        select(Vendor.id)
        .where(
            Vendor.organization_id == organization_id,
            or_(
                and_(Vendor.gstin == gstin, literal(bool(gstin))),
                and_(
                    func.regexp_replace(func.lower(Vendor.name), "[^a-z0-9]+", "", "g")
                    == vendor_name,
                    literal(bool(vendor_name)),
                ),
            ),
        )
        .limit(1)
    )
    invoice = db.scalar(
        select(InvoiceRecord).where(
            InvoiceRecord.organization_id == organization_id,
            InvoiceRecord.document_version_id == version.id,
        )
    )
    if invoice is None:
        invoice = InvoiceRecord(organization_id=organization_id, document_version_id=version.id)
        db.add(invoice)
    invoice.content_sha256 = version.content_sha256
    invoice.vendor_key = facts.vendor
    invoice.invoice_key = facts.number
    invoice.invoice_date = facts.invoice_date
    invoice.total = facts.total
    invoice.currency = facts.currency
    db.flush()
    db.execute(
        delete(ValidationIssue).where(
            ValidationIssue.organization_id == organization_id,
            ValidationIssue.invoice_id == invoice.id,
        )
    )
    issues = [
        issue for issue in facts.issues if vendor is None or issue.code != "vendor_unverified"
    ]
    if unclassified:
        issues.append(Issue(
            "unclassified", "document_type", "warning", "Unclassified, needs human review."
        ))
    elif value(fields.po_number):
        issues.extend(
            Issue("po_discrepancy", "po_number", "warning", message[:250])
            for message in discrepancies(db, organization_id, fields)
        )
    db.add_all(
        ValidationIssue(
            organization_id=organization_id,
            invoice_id=invoice.id,
            code=issue.code,
            field=issue.field,
            reason=issue.reason,
            severity=issue.severity,
        )
        for issue in issues
    )
    db.execute(
        delete(InvoiceLineItem).where(
            InvoiceLineItem.organization_id == organization_id,
            InvoiceLineItem.invoice_id == invoice.id,
        )
    )
    db.add_all(
        InvoiceLineItem(
            organization_id=organization_id,
            invoice_id=invoice.id,
            position=position,
            description=value(line.description) or None,
            quantity=parse_quantity(value(line.quantity)),
            unit_price=parse_money(value(line.unit_price)),
            line_total=parse_money(value(line.total)),
            source=line.model_dump(mode="json"),
        )
        for position, line in enumerate(fields.line_items or [], start=1)
    )
    duplicate_confidence = None if unclassified else detect(db, invoice, version, fields)
    risk = assess(
        issues, duplicate_confidence, fields, vendor is None and bool(gstin or vendor_name)
    )
    invoice.risk_level = risk.level
    invoice.risk_reasons = risk.reasons
    return invoice
