from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.extraction.schema import InvoiceFields
from app.purchasing.models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, Vendor
from app.validation.invoice import CENTS, normalize, parse_money, value


def discrepancies(db: Session, organization_id: UUID, fields: InvoiceFields) -> list[str]:
    number = value(fields.po_number)
    if not number:
        return ["Purchase order number is missing."]
    order = db.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.organization_id == organization_id,
            func.lower(PurchaseOrder.number) == number.casefold(),
        )
    )
    if order is None:
        return ["Referenced purchase order was not found in this organization."]
    errors = []
    vendor = db.scalar(
        select(Vendor).where(
            Vendor.organization_id == organization_id,
            Vendor.id == order.vendor_id,
        )
    )
    if vendor is None or normalize(vendor.name) != normalize(value(fields.vendor_name)):
        errors.append("Invoice vendor differs from the purchase order vendor.")
    if value(fields.currency).upper() != order.currency:
        errors.append("Invoice currency differs from the purchase order currency.")
    po_items = list(
        db.scalars(
            select(PurchaseOrderItem).where(
                PurchaseOrderItem.organization_id == organization_id,
                PurchaseOrderItem.purchase_order_id == order.id,
            )
        )
    )
    by_description = {normalize(item.description): item for item in po_items}
    if len(by_description) != len(po_items):
        errors.append(
            "The order has multiple items with the same description; verify the line mapping."
        )
    received_quantities = dict(
        db.execute(
            select(GoodsReceipt.order_item_id, func.sum(GoodsReceipt.quantity))
            .where(
                GoodsReceipt.organization_id == organization_id,
                GoodsReceipt.order_item_id.in_([item.id for item in po_items]),
            )
            .group_by(GoodsReceipt.order_item_id)
        )
        .tuples()
        .all()
    )
    invoiced_quantities: dict[UUID, Decimal] = {}
    if not fields.line_items:
        errors.append("Invoice line items are missing.")
    for line in fields.line_items or []:
        description = value(line.description)
        item = by_description.get(normalize(description))
        if item is None:
            errors.append(f"No purchase order item matches {description or 'an unnamed line'}.")
            continue
        try:
            quantity = Decimal(value(line.quantity))
        except ArithmeticError:
            errors.append(f"Quantity is missing or invalid for {description}.")
            continue
        if not quantity.is_finite() or quantity <= 0:
            errors.append(f"Quantity is missing or invalid for {description}.")
            continue
        invoiced_quantities[item.id] = invoiced_quantities.get(item.id, Decimal(0)) + quantity
        if invoiced_quantities[item.id] > item.quantity:
            errors.append(f"Invoiced quantity exceeds the purchase order for {description}.")
        if invoiced_quantities[item.id] > received_quantities.get(item.id, Decimal(0)):
            errors.append(f"Received quantity is below the invoiced amount for {description}.")
        if parse_money(value(line.unit_price)) != item.unit_price:
            errors.append(f"Unit price differs from the purchase order for {description}.")
    subtotal = Decimal(0)
    tax = Decimal(0)
    for item in po_items:
        billed_quantity = invoiced_quantities.get(item.id)
        if billed_quantity is None:
            continue
        subtotal += item.unit_price * billed_quantity
        tax += (item.tax * billed_quantity / item.quantity).quantize(CENTS)
    if parse_money(value(fields.total)) != (subtotal + tax).quantize(CENTS):
        errors.append("Invoice total differs from the purchase order.")
    if parse_money(value(fields.tax_amount)) != tax:
        errors.append("Invoice tax differs from the purchase order.")
    return errors
