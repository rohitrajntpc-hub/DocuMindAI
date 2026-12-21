from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_purchasing import organization

from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.purchasing.match import discrepancies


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
