from datetime import date
from decimal import Decimal

import pytest
from matrix_support import field, seed_org
from sqlalchemy.orm import Session

from app.extraction.schema import InvoiceFields, LineItem
from app.purchasing.match import discrepancies
from app.purchasing.models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, Vendor

pytestmark = [pytest.mark.po_matrix, pytest.mark.financial, pytest.mark.edge]


@pytest.mark.parametrize(
    ("case", "warning"),
    [
        ("perfect", None),
        ("missing-number", "number is missing"),
        ("unknown-number", "not found in this organization"),
        ("foreign-order", "not found in this organization"),
        ("vendor", "vendor differs"),
        ("currency", "currency differs"),
        ("no-receipt", "Received quantity is below"),
        ("short-receipt", "Received quantity is below"),
        ("partial-delivery", None),
        ("over-order", "exceeds the purchase order"),
        ("unit-price", "Unit price differs"),
        ("tax", "Invoice tax differs"),
        ("total", "Invoice total differs"),
        ("extra-line", "matches Gift wrapping"),
        ("missing-quantity", "Quantity is missing or invalid"),
        ("negative-quantity", "Quantity is missing or invalid"),
        ("scientific-quantity", "Quantity is missing or invalid"),
        ("split-exceeds-receipt", "Received quantity is below"),
        ("normalized-description", None),
        ("ambiguous-description", "multiple items with the same description"),
        ("case-folded-reference", None),
        ("fractional-quantity", None),
    ],
)
def test_po_match_compares_per_tenant_quantities_prices_tax_and_amounts(
    database, case, warning
) -> None:
    with Session(database) as db:
        org = seed_org(db)
        supplier_org = seed_org(db) if case == "foreign-order" else org
        vendor = Vendor(organization_id=supplier_org.id, name="Synthetic Supplies")
        db.add(vendor)
        db.flush()
        order = PurchaseOrder(
            organization_id=supplier_org.id,
            vendor_id=vendor.id,
            number="PO-2026",
            currency="INR",
            order_date=date(2026, 1, 1),
        )
        db.add(order)
        db.flush()

        def item(line_number: int, description: str):
            row = PurchaseOrderItem(
                organization_id=supplier_org.id,
                purchase_order_id=order.id,
                line_number=line_number,
                description=description,
                quantity=Decimal("10"),
                unit_price=Decimal("10"),
                tax=Decimal("10"),
            )
            db.add(row)
            db.flush()
            return row

        primary = item(1, "Laser Paper")
        if case == "ambiguous-description":
            item(2, "Laser-Paper")
        received = {
            "short-receipt": "1",
            "partial-delivery": "2",
            "split-exceeds-receipt": "3",
        }.get(case, "10")
        if case != "no-receipt":
            db.add(
                GoodsReceipt(
                    organization_id=supplier_org.id,
                    order_item_id=primary.id,
                    reference="RCV-QA",
                    received_on=date(2026, 1, 2),
                    quantity=Decimal(received),
                )
            )
        quantity = {
            "over-order": "11",
            "negative-quantity": "-2",
            "scientific-quantity": "2e0",
            "fractional-quantity": "2.5",
        }.get(case, "2")
        lines = [
            LineItem(
                description=field(
                    "laser-paper" if case == "normalized-description" else "Laser Paper"
                ),
                quantity=None if case == "missing-quantity" else field(quantity),
                unit_price=field("9.99" if case == "unit-price" else "10.00"),
            )
        ]
        if case == "extra-line":
            lines.append(LineItem(description=field("Gift wrapping"), quantity=field("1")))
        if case == "split-exceeds-receipt":
            lines.append(lines[0])
        fields = InvoiceFields(
            vendor_name=field("Unknown Supplier" if case == "vendor" else vendor.name),
            currency=field("USD" if case == "currency" else "INR"),
            po_number=None
            if case == "missing-number"
            else field(
                {"unknown-number": "PO-OTHER", "case-folded-reference": "po-2026"}.get(
                    case, order.number
                )
            ),
            tax_amount=field({"tax": "1.99", "fractional-quantity": "2.50"}.get(case, "2.00")),
            total=field({"total": "21.99", "fractional-quantity": "27.50"}.get(case, "22.00")),
            line_items=lines,
        )
        before = fields.model_dump_json()
        reasons = discrepancies(db, org.id, fields)
        assert fields.model_dump_json() == before
        if warning is None:
            assert reasons == []
        else:
            assert any(warning in reason for reason in reasons), reasons
