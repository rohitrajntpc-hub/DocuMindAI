from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Date, ForeignKeyConstraint, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.identity.models import Base
from app.validation.risk import RiskLevel


class InvoiceRecord(Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("organization_id", "document_version_id"),
        UniqueConstraint("id", "organization_id"),
        ForeignKeyConstraint(
            ["document_version_id", "organization_id"],
            ["document_versions.id", "document_versions.organization_id"],
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(index=True)
    document_version_id: Mapped[UUID]
    vendor_key: Mapped[str] = mapped_column(String(250))
    invoice_key: Mapped[str] = mapped_column(String(250))
    content_sha256: Mapped[str] = mapped_column(String(64))
    total: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    invoice_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3))
    risk_level: Mapped[RiskLevel | None] = mapped_column(String(8))
    risk_reasons: Mapped[list[str] | None] = mapped_column(JSONB)


class ValidationIssue(Base):
    __tablename__ = "validation_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ["invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(index=True)
    invoice_id: Mapped[UUID]
    code: Mapped[str] = mapped_column(String(64))
    field: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str] = mapped_column(String(250))
    severity: Mapped[str] = mapped_column(String(16))


class DuplicateMatch(Base):
    __tablename__ = "duplicate_matches"
    __table_args__ = (
        UniqueConstraint("invoice_id", "matched_invoice_id"),
        ForeignKeyConstraint(
            ["invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
        ForeignKeyConstraint(
            ["matched_invoice_id", "organization_id"], ["invoices.id", "invoices.organization_id"]
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(index=True)
    invoice_id: Mapped[UUID]
    matched_invoice_id: Mapped[UUID]
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    reason: Mapped[str] = mapped_column(String(250))


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "invoice_id", "position"),
        ForeignKeyConstraint(
            ["invoice_id", "organization_id"],
            ["invoices.id", "invoices.organization_id"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID]
    invoice_id: Mapped[UUID]
    position: Mapped[int]
    description: Mapped[str | None] = mapped_column(String(250))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    line_total: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    source: Mapped[dict[str, Any]] = mapped_column(JSONB)
