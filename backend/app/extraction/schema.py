from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_LINE_ITEMS = 200
LOW_CONFIDENCE = 0.65

DocumentType = Literal["invoice", "purchase_order", "receipt", "contract", "unclassified"]


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(ge=1, le=50)
    snippet: str = Field(min_length=1, max_length=400)
    confidence: float = Field(ge=0, le=1)
    bounding_box: tuple[float, float, float, float] | None = None


class ExtractedValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=250)
    evidence: Evidence


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: ExtractedValue | None = None
    quantity: ExtractedValue | None = None
    unit_price: ExtractedValue | None = None
    total: ExtractedValue | None = None


class InvoiceFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_name: ExtractedValue | None = None
    vendor_gstin: ExtractedValue | None = None
    invoice_number: ExtractedValue | None = None
    invoice_date: ExtractedValue | None = None
    due_date: ExtractedValue | None = None
    po_number: ExtractedValue | None = None
    subtotal: ExtractedValue | None = None
    tax_amount: ExtractedValue | None = None
    cgst: ExtractedValue | None = None
    sgst: ExtractedValue | None = None
    igst: ExtractedValue | None = None
    total: ExtractedValue | None = None
    currency: ExtractedValue | None = None
    payment_terms: ExtractedValue | None = None
    line_rounding: ExtractedValue | None = None
    supplier_state: ExtractedValue | None = None
    gst_rate: ExtractedValue | None = None
    total_in_words: ExtractedValue | None = None
    line_items: list[LineItem] | None = Field(default=None, max_length=MAX_LINE_ITEMS)
