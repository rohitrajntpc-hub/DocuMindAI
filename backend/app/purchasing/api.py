import csv
import io
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.documents.limits import RECEIPT_CSV_MAX_BYTES, RECEIPT_LIMIT_DETAIL
from app.documents.storage import UploadError
from app.identity.api import Db, require_permission
from app.identity.models import User
from app.identity.service import audit
from app.purchasing.match import discrepancies
from app.purchasing.models import GoodsReceipt, PurchaseOrder, PurchaseOrderItem, Vendor
from app.purchasing.schemas import (
    ItemView,
    OrderInput,
    OrderView,
    ReceiptInput,
    ReceiptView,
    VendorInput,
    VendorView,
)
from app.review.service import current, source_fields
from app.validation.invoice import valid_gstin

router = APIRouter(prefix="/organizations/{organization_id}/purchasing", tags=["purchasing"])
Reader = Annotated[User, Depends(require_permission("organization:read"))]
Manager = Annotated[User, Depends(require_permission("purchasing:write"))]


def commit(db: Db) -> None:
    try:
        db.commit()
    except IntegrityError as problem:
        db.rollback()
        raise UploadError(409, "A record with the same reference already exists") from problem


def vendor_view(row: Vendor) -> VendorView:
    return VendorView(id=row.id, name=row.name, gstin=row.gstin)


@router.get("/vendors")
def vendors(
    organization_id: UUID,
    db: Db,
    reader: Reader,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[VendorView]:
    rows = db.scalars(
        select(Vendor)
        .where(Vendor.organization_id == organization_id)
        .order_by(Vendor.name, Vendor.id)
        .limit(100)
        .offset(offset)
    )
    return [vendor_view(row) for row in rows]


@router.post("/vendors", status_code=201)
def create_vendor(organization_id: UUID, body: VendorInput, db: Db, actor: Manager) -> VendorView:
    if body.gstin and not valid_gstin(body.gstin):
        raise UploadError(422, "GSTIN format or check digit is invalid")
    row = Vendor(organization_id=organization_id, **body.model_dump())
    db.add(row)
    try:
        db.flush()
    except IntegrityError as problem:
        db.rollback()
        raise UploadError(409, "Vendor already exists") from problem
    audit(db, actor.id, "vendor.created", organization_id, row.id)
    commit(db)
    return vendor_view(row)


def order_items(
    db: Db, organization_id: UUID, order_ids: list[UUID]
) -> dict[UUID, list[PurchaseOrderItem]]:
    grouped: dict[UUID, list[PurchaseOrderItem]] = {identity: [] for identity in order_ids}
    if grouped:
        items = db.scalars(
            select(PurchaseOrderItem)
            .where(
                PurchaseOrderItem.organization_id == organization_id,
                PurchaseOrderItem.purchase_order_id.in_(order_ids),
            )
            .order_by(PurchaseOrderItem.line_number)
        )
        for item in items:
            grouped[item.purchase_order_id].append(item)
    return grouped


def order_view(order: PurchaseOrder, items: list[PurchaseOrderItem]) -> OrderView:
    return OrderView(
        id=order.id,
        number=order.number,
        vendor_id=order.vendor_id,
        currency=order.currency,
        order_date=order.order_date,
        items=[
            ItemView(
                id=i.id,
                line_number=i.line_number,
                description=i.description,
                quantity=i.quantity,
                unit_price=i.unit_price,
                tax=i.tax,
            )
            for i in items
        ],
    )


@router.get("/orders")
def orders(
    organization_id: UUID,
    db: Db,
    reader: Reader,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[OrderView]:
    rows = list(
        db.scalars(
            select(PurchaseOrder)
            .where(PurchaseOrder.organization_id == organization_id)
            .order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id)
            .limit(50)
            .offset(offset)
        )
    )
    grouped = order_items(db, organization_id, [row.id for row in rows])
    return [order_view(row, grouped[row.id]) for row in rows]


@router.post("/orders", status_code=201)
def create_order(organization_id: UUID, body: OrderInput, db: Db, actor: Manager) -> OrderView:
    vendor = db.scalar(
        select(Vendor).where(
            Vendor.id == body.vendor_id,
            Vendor.organization_id == organization_id,
        )
    )
    if vendor is None:
        raise UploadError(404, "Vendor not found")
    order = PurchaseOrder(
        organization_id=organization_id,
        vendor_id=vendor.id,
        number=body.number.upper(),
        currency=body.currency,
        order_date=body.order_date,
    )
    db.add(order)
    try:
        db.flush()
    except IntegrityError as problem:
        db.rollback()
        raise UploadError(409, "Purchase order already exists") from problem
    for line, item in enumerate(body.items, start=1):
        db.add(
            PurchaseOrderItem(
                organization_id=organization_id,
                purchase_order_id=order.id,
                line_number=line,
                **item.model_dump(),
            )
        )
    audit(db, actor.id, "purchase_order.created", organization_id, order.id)
    commit(db)
    items = order_items(db, organization_id, [order.id])
    return order_view(order, items[order.id])


@router.post("/receipts", status_code=201)
def create_receipts(
    organization_id: UUID,
    body: list[ReceiptInput],
    db: Db,
    actor: Manager,
) -> list[ReceiptView]:
    if not 1 <= len(body) <= 500:
        raise UploadError(422, "Provide between 1 and 500 receipt rows")
    allowed = set(
        db.scalars(
            select(PurchaseOrderItem.id).where(
                PurchaseOrderItem.organization_id == organization_id,
                PurchaseOrderItem.id.in_({item.item_id for item in body}),
            )
        )
    )
    if any(item.item_id not in allowed for item in body):
        raise UploadError(404, "Purchase order item not found")
    rows = [
        GoodsReceipt(
            organization_id=organization_id,
            order_item_id=item.item_id,
            reference=item.reference,
            received_on=item.received_on,
            quantity=item.quantity,
        )
        for item in body
    ]
    db.add_all(rows)
    audit(db, actor.id, "goods_receipts.imported", organization_id)
    commit(db)
    return [
        ReceiptView(
            id=row.id,
            item_id=row.order_item_id,
            reference=row.reference,
            received_on=row.received_on,
            quantity=row.quantity,
        )
        for row in rows
    ]


@router.post("/receipts/import", status_code=201)
def csv_receipts(
    organization_id: UUID,
    db: Db,
    actor: Manager,
    file: Annotated[UploadFile, File()],
) -> list[ReceiptView]:
    raw = file.file.read(RECEIPT_CSV_MAX_BYTES + 1)
    if len(raw) > RECEIPT_CSV_MAX_BYTES:
        raise UploadError(413, RECEIPT_LIMIT_DETAIL)
    try:
        csv_rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        expected = {"item_id", "reference", "received_on", "quantity"}
        if set(csv_rows.fieldnames or []) != expected:
            raise UploadError(
                422, "CSV requires item_id, reference, received_on and quantity columns"
            )
        rows = [ReceiptInput.model_validate(row) for row in csv_rows]
    except (UnicodeError, csv.Error, ValidationError) as exc:
        raise UploadError(422, "Receipt CSV contains an invalid row") from exc
    return create_receipts(organization_id, rows, db, actor)


@router.get("/matches/{document_id}")
def report(
    organization_id: UUID, document_id: UUID, db: Db, reader: Reader
) -> dict[str, list[str]]:
    _, version, workflow = current(db, organization_id, document_id)
    return {
        "discrepancies": discrepancies(db, organization_id, source_fields(db, version, workflow))
    }
