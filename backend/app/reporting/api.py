import csv
import io
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

import pymupdf
from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.documents.models import Document, DocumentVersion
from app.identity.api import Db, require_permission
from app.identity.models import User
from app.validation.models import InvoiceRecord

router = APIRouter(prefix="/organizations/{organization_id}", tags=["reports"])
Reporter = Annotated[User, Depends(require_permission("reports:read"))]


def spreadsheet_safe(text: str) -> str:
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + text
    return text


@router.get("/reports/invoices/{format_name}")
def invoice_report(
    organization_id: UUID,
    format_name: Literal["csv", "pdf"],
    db: Db,
    reader: Reporter,
) -> Response:
    candidate = aliased(DocumentVersion)
    latest = (
        select(func.max(candidate.number))
        .where(candidate.document_id == Document.id, candidate.organization_id == organization_id)
        .correlate(Document)
        .scalar_subquery()
    )
    query = (
        select(
            Document.title,
            InvoiceRecord.currency,
            InvoiceRecord.total,
            InvoiceRecord.invoice_date,
            Document.status,
        )
        .join(DocumentVersion, DocumentVersion.id == InvoiceRecord.document_version_id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            InvoiceRecord.organization_id == organization_id,
            DocumentVersion.organization_id == organization_id,
            Document.organization_id == organization_id,
            Document.deleted_at.is_(None),
            DocumentVersion.number == latest,
        )
        .order_by(Document.id)
        .limit(1000)
    )
    rows = db.execute(query).all()
    headers = {
        "Content-Disposition": f'attachment; filename="invoices.{format_name}"',
        "Cache-Control": "private, no-store",
    }
    if format_name == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["Document", "Currency", "Total", "Invoice date", "Status"])
        for title, currency, total, invoice_date, status in rows:
            writer.writerow([spreadsheet_safe(title), currency, total, invoice_date, status])
        return Response(
            stream.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers
        )
    with pymupdf.open() as pdf:
        for start in range(0, max(1, len(rows)), 30):
            page = pdf.new_page()
            page.insert_text((45, 50), "DocuMind AI · Invoice report", fontsize=18)
            if not rows:
                page.insert_text((45, 88), "No invoices found.")
            for row_number, row in enumerate(rows[start : start + 30], start=1):
                title, currency, total, invoice_date, status = row
                shown_total: Decimal | str = total if total is not None else "-"
                line = f"{invoice_date or '-'}  {title[:46]}  {currency} {shown_total}  [{status}]"
                page.insert_text((45, 67 + row_number * 22), line, fontsize=9)
        return Response(pdf.tobytes(), media_type="application/pdf", headers=headers)
