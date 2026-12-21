from decimal import Decimal
from io import BytesIO
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_purchasing import PASSWORD, organization

from app.documents.service import upload
from app.extraction.jobs import claim, finish
from app.extraction.models import ExtractedField, ProcessingJob
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.identity.models import Membership
from app.purchasing.match import discrepancies
from app.settings import Settings
from app.validation.models import InvoiceLineItem, ValidationIssue


def field(value: str) -> ExtractedValue:
    return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))


def line() -> LineItem:
    return LineItem(description=field("Paper"), quantity=field("1"), unit_price=field("10"))


@pytest.fixture
def received_order(client: TestClient, deliveries: dict) -> UUID:
    scope, owner = organization(client, deliveries, "partial-match@example.com")
    vendor = client.post(f"{scope}/vendors", headers=owner, json={"name": "Supplier"})
    assert vendor.status_code == 201
    order = client.post(
        f"{scope}/orders",
        headers=owner,
        json={
            "number": "PO-PART",
            "vendor_id": vendor.json()["id"],
            "currency": "INR",
            "order_date": "2026-01-01",
            "items": [
                {"description": "Paper", "quantity": "10", "unit_price": "10", "tax": "13.07"},
            ],
        },
    )
    assert order.status_code == 201, order.text
    receipt = client.post(
        f"{scope}/receipts",
        headers=owner,
        json=[
            {
                "item_id": order.json()["items"][0]["id"],
                "reference": "GR-PART",
                "received_on": "2026-01-02",
                "quantity": "10",
            }
        ],
    )
    assert receipt.status_code == 201, receipt.text
    return UUID(scope.split("/")[2])


@pytest.mark.parametrize(
    ("invoice_total", "invoice_tax", "expected_discrepancies"),
    [
        ("11.31", "1.31", []),
        (
            "113.07",
            "13.07",
            [
                "Invoice total differs from the purchase order.",
                "Invoice tax differs from the purchase order.",
            ],
        ),
    ],
)
def test_three_way_match_uses_only_invoiced_quantities(
    received_order: UUID,
    database: Engine,
    invoice_total: str,
    invoice_tax: str,
    expected_discrepancies: list[str],
) -> None:
    invoice = InvoiceFields(
        po_number=field("PO-PART"),
        vendor_name=field("Supplier"),
        currency=field("INR"),
        total=field(invoice_total),
        tax_amount=field(invoice_tax),
        line_items=[line()],
    )
    with Session(database) as db:
        assert discrepancies(db, received_order, invoice) == expected_discrepancies


def test_three_way_match_loads_receipts_once_for_multiple_lines(
    received_order: UUID, database: Engine
) -> None:
    invoice = InvoiceFields(
        po_number=field("PO-PART"),
        vendor_name=field("Supplier"),
        currency=field("INR"),
        total=field("22.61"),
        tax_amount=field("2.61"),
        line_items=[line(), line()],
    )
    receipt_queries = []

    def count_receipt_query(conn, cursor, statement, parameters, context, executemany) -> None:
        if "FROM goods_receipts" in statement:
            receipt_queries.append(statement)

    event.listen(database, "before_cursor_execute", count_receipt_query)
    try:
        with Session(database) as db:
            assert discrepancies(db, received_order, invoice) == []
    finally:
        event.remove(database, "before_cursor_execute", count_receipt_query)
    assert len(receipt_queries) == 1


@pytest.mark.parametrize(
    ("totals", "expected_count"),
    [(("11.31", "1.31"), 0), (("113.07", "13.07"), 2)],
)
def test_worker_persists_po_discrepancies_for_human_review(
    client: TestClient,
    received_order: UUID,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
    totals: tuple[str, str],
    expected_count: int,
) -> None:
    settings.document_storage = tmp_path
    fields = InvoiceFields(
        po_number=field("PO-PART"),
        vendor_name=field("Supplier"),
        currency=field("INR"),
        total=field(totals[0]),
        tax_amount=field(totals[1]),
        line_items=[line()],
    )
    with Session(database, expire_on_commit=False) as db:
        actor = db.scalar(
            select(Membership.user_id).where(Membership.organization_id == received_order)
        )
        assert actor is not None
        document = upload(
            db,
            settings,
            received_order,
            actor,
            "po-invoice.pdf",
            BytesIO(b"%PDF-1.7\nPurchase order invoice fixture"),
        )
        job = db.scalar(
            select(ProcessingJob).where(ProcessingJob.organization_id == received_order)
        )
        assert job is not None
        taken = claim(db, job.id, received_order)
        assert taken is not None and taken[0].lease_id is not None
        finish(
            db,
            job.id,
            received_order,
            taken[0].lease_id,
            state={"document_type": "invoice", "provider": "local", "fields": fields},
        )
        db.refresh(document)
        assert document.status == "needs_review"
        extracted = db.scalar(
            select(ExtractedField).where(ExtractedField.field_name == "vendor_name")
        )
        assert extracted is not None and extracted.value == "Supplier"
        assert extracted.evidence["page"] == 1
        normalized = db.scalar(select(InvoiceLineItem))
        assert normalized is not None
        assert normalized.quantity == Decimal("1") and normalized.unit_price == Decimal("10")
        assert normalized.line_total is None
        outcomes = list(
            db.scalars(
                select(ValidationIssue).where(
                    ValidationIssue.organization_id == received_order,
                    ValidationIssue.code == "po_discrepancy",
                )
            )
        )
    assert len(outcomes) == expected_count
    assert all(issue.field == "po_number" and issue.severity == "warning" for issue in outcomes)

    access = client.post(
        "/auth/login", json={"email": "partial-match@example.com", "password": PASSWORD}
    )
    assert access.status_code == 200
    headers = {"Authorization": f"Bearer {access.json()['access_token']}"}
    response = client.get(
        f"/organizations/{received_order}/invoices/{document.id}/lines", headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()[0]["unit_price"] == "10.00"
    assert response.json()[0]["source"]["description"]["value"] == "Paper"
