from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.purchasing.match import discrepancies
from test_purchasing import organization


def field(value: str) -> ExtractedValue:
    return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))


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
    client: TestClient,
    deliveries: dict,
    database: Engine,
    invoice_total: str,
    invoice_tax: str,
    expected_discrepancies: list[str],
) -> None:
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
    invoice = InvoiceFields(
        po_number=field("PO-PART"),
        vendor_name=field("Supplier"),
        currency=field("INR"),
        total=field(invoice_total),
        tax_amount=field(invoice_tax),
        line_items=[LineItem(description=field("Paper"), quantity=field("1"), unit_price=field("10"))],
    )
    organization_id = UUID(scope.split("/")[2])
    with Session(database) as db:
        assert discrepancies(db, organization_id, invoice) == expected_discrepancies
