from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=4)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]


class VendorInput(BaseModel):
    name: Name
    gstin: Annotated[str, StringConstraints(to_upper=True, min_length=15, max_length=15)] | None = (
        None
    )


class VendorView(VendorInput):
    id: UUID


class ItemInput(BaseModel):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)
    ]
    quantity: Quantity
    unit_price: Amount
    tax: Amount = Decimal(0)


class OrderInput(BaseModel):
    number: Reference
    vendor_id: UUID
    currency: Currency
    order_date: date
    items: list[ItemInput] = Field(min_length=1, max_length=250)


class ItemView(ItemInput):
    id: UUID
    line_number: int


class OrderView(BaseModel):
    id: UUID
    number: str
    vendor_id: UUID
    currency: str
    order_date: date
    items: list[ItemView]


class ReceiptInput(BaseModel):
    item_id: UUID
    reference: Reference
    received_on: date
    quantity: Quantity


class ReceiptView(ReceiptInput):
    id: UUID
