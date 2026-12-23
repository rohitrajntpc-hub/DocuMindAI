import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from app.extraction.schema import LOW_CONFIDENCE, ExtractedValue, InvoiceFields
from app.validation.amount_words import rupees_in_words

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
MONEY = re.compile(r"^-?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?$")
NUMBER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ./_-]{0,63}$")
GSTIN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[A-Z0-9]$")
CENTS = Decimal("0.01")
MAX_MONEY = Decimal("9999999999999999.99")
CURRENCY_PREFIX = re.compile(r"^(INR|USD|EUR|GBP|₹|\$|€|£)\s*", re.I)
# State codes used by the GST e-invoice supplier-state field.
GST_STATES = {
    name: f"{code:02d}"
    for code, name in enumerate(
        (
            "",
            "jammuandkashmir",
            "himachalpradesh",
            "punjab",
            "chandigarh",
            "uttarakhand",
            "haryana",
            "delhi",
            "rajasthan",
            "uttarpradesh",
            "bihar",
            "sikkim",
            "arunachalpradesh",
            "nagaland",
            "manipur",
            "mizoram",
            "tripura",
            "meghalaya",
            "assam",
            "westbengal",
            "jharkhand",
            "odisha",
            "chhattisgarh",
            "madhyapradesh",
            "gujarat",
            "damananddiu",
            "dadraandnagarhavelianddamananddiu",
            "maharashtra",
            "",
            "karnataka",
            "goa",
            "lakshadweep",
            "kerala",
            "tamilnadu",
            "puducherry",
            "andamanandnicobarislands",
            "telangana",
            "andhrapradesh",
            "ladakh",
        )
    )
    if name
}
GST_STATES.update({"odissa": "21", "orissa": "21", "newdelhi": "07", "pondicherry": "34"})
SYMBOL_CURRENCIES = {
    "₹": {"INR"},
    "€": {"EUR"},
    "£": {"GBP", "FKP", "GIP", "SHP"},
    "$": {
        "USD",
        "AUD",
        "BBD",
        "BMD",
        "BND",
        "BSD",
        "BZD",
        "CAD",
        "FJD",
        "GYD",
        "HKD",
        "JMD",
        "KYD",
        "LRD",
        "MXN",
        "NAD",
        "NZD",
        "SGD",
        "SBD",
        "SRD",
        "TTD",
        "TWD",
        "XCD",
    },
}


@dataclass(frozen=True)
class Issue:
    code: str
    field: str
    severity: str
    reason: str


@dataclass(frozen=True)
class InvoiceFacts:
    vendor: str
    number: str
    total: Decimal | None
    invoice_date: date | None
    currency: str
    issues: tuple[Issue, ...]


def value(field: ExtractedValue | None) -> str:
    return field.value.strip() if field is not None else ""


def valid_gstin(gstin: str) -> bool:
    code = gstin.strip().upper()
    if not GSTIN.fullmatch(code):
        return False
    weighted = [
        ALPHABET.index(character) * (1 + index % 2) for index, character in enumerate(code[:14])
    ]
    remainder = sum(sum(divmod(product, 36)) for product in weighted) % 36
    return ALPHABET[(-remainder) % 36] == code[-1]


def parse_money(text: str) -> Decimal | None:
    clean = text.strip()
    clean = CURRENCY_PREFIX.sub("", clean)
    if not MONEY.fullmatch(clean):
        return None
    try:
        amount = Decimal(clean.replace(",", ""))
    except InvalidOperation:
        return None
    if abs(amount) > MAX_MONEY:
        return None
    return amount.quantize(CENTS)


def parse_quantity(text: str) -> Decimal | None:
    if not re.fullmatch(r"\d{1,12}(?:\.\d{1,6})?", text):
        return None
    return Decimal(text)


def parse_date(text: str, india: bool) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    formats = ("%d/%m/%Y", "%d-%m-%Y") if india else ("%m/%d/%Y",)
    for pattern in formats:
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.casefold())


def validate(fields: InvoiceFields, locale: str) -> InvoiceFacts:
    issues: list[Issue] = []

    def flag(code: str, field: str, reason: str, severity: str = "error") -> None:
        issues.append(Issue(code, field, severity, reason))

    def arithmetic(
        code: str, field: str, reason: str, *inputs: ExtractedValue | None
    ) -> None:
        if any(item is not None and item.evidence.confidence < LOW_CONFIDENCE for item in inputs):
            flag(code, field, reason + " Low-confidence extraction needs human review.", "warning")
        else:
            flag(code, field, reason)

    required = ("vendor_name", "invoice_number", "invoice_date", "total", "currency")
    for name in required:
        if not value(getattr(fields, name)):
            flag("required", name, "This field is needed to verify the invoice.")
    # Optional values can be genuinely absent. Explain which checks cannot be completed
    # without treating an absent value as evidence of a mismatch.
    total_inputs = ("subtotal", "tax_amount", "total")
    if any(value(getattr(fields, name)) for name in total_inputs):
        for name in total_inputs[:2]:
            if not value(getattr(fields, name)):
                flag("field_missing", name, "Missing value prevents checking the total.", "warning")
    if value(fields.invoice_date) and not value(fields.due_date):
        flag("field_missing", "due_date", "Due date is unavailable for comparison.", "warning")
    gst_parts = ("cgst", "sgst", "igst")
    gst_expected = value(fields.currency).upper() == "INR" or any(
        value(getattr(fields, name)) for name in gst_parts
    )
    if locale == "IN" and gst_expected and not value(fields.vendor_gstin):
        flag("field_missing", "vendor_gstin", "GSTIN is unavailable for checksum.", "warning")
    if locale == "IN" and gst_expected and (parse_money(value(fields.tax_amount)) or 0) > 0:
        if not any(value(getattr(fields, name)) for name in gst_parts):
            flag("field_missing", "tax_components", "GST components are unavailable.", "warning")
    vendor = value(fields.vendor_name)
    gstin = value(fields.vendor_gstin)
    india = locale == "IN"
    if gstin and india and not valid_gstin(gstin):
        flag("gstin_checksum", "vendor_gstin", "GSTIN format or check digit is invalid.", "warning")
    elif gstin and india:
        state = normalize(value(fields.supplier_state))
        state_code = state if state in GST_STATES.values() else GST_STATES.get(state)
        if state_code and state_code != gstin[:2]:
            flag(
                "gstin_state_mismatch",
                "vendor_gstin",
                "GSTIN differs from the printed supplier state.",
            )
    if vendor:
        flag(
            "vendor_unverified",
            "vendor_name",
            "Confirm this vendor against the vendor register.",
            "warning",
        )
    number = value(fields.invoice_number)
    if number and not NUMBER.fullmatch(number):
        flag("invoice_number", "invoice_number", "Invoice number does not meet the format rule.")
    invoice_date = parse_date(value(fields.invoice_date), india)
    due_date = parse_date(value(fields.due_date), india)
    if value(fields.invoice_date) and invoice_date is None:
        flag("invalid_date", "invoice_date", "Invoice date could not be parsed.")
    if value(fields.due_date) and due_date is None:
        flag("invalid_date", "due_date", "Due date could not be parsed.")
    if due_date and invoice_date and due_date < invoice_date:
        flag("due_before_invoice", "due_date", "Due date precedes the invoice date.")
    currency = value(fields.currency).upper()

    def check_currency(raw: str, field: str) -> None:
        prefix = CURRENCY_PREFIX.match(raw)
        if prefix and re.fullmatch(r"[A-Z]{3}", currency):
            marker = prefix.group(1).upper()
            if currency not in SYMBOL_CURRENCIES.get(marker, {marker}):
                flag(
                    "currency_symbol_mismatch",
                    field,
                    "The printed currency conflicts with the invoice currency.",
                )

    amounts = {}
    for name in ("subtotal", "tax_amount", "cgst", "sgst", "igst", "total"):
        raw = value(getattr(fields, name))
        check_currency(raw, name)
        amount = parse_money(raw)
        if raw and amount is None:
            flag(
                "invalid_money",
                name,
                "Amount is invalid or has more than two decimal places.",
                "warning",
            )
        amounts[name] = amount
    subtotal, tax, total = amounts["subtotal"], amounts["tax_amount"], amounts["total"]
    if subtotal is not None and tax is not None and total is not None and subtotal + tax != total:
        arithmetic(
            "total_mismatch", "total", "Subtotal plus tax differs from the invoice total.",
            fields.subtotal, fields.tax_amount, fields.total,
        )
    spelled_total = rupees_in_words(value(fields.total_in_words)) if currency == "INR" else None
    if total is not None and spelled_total is not None and total != spelled_total:
        arithmetic(
            "amount_words_mismatch", "total", "The amount in words differs from the figure.",
            fields.total, fields.total_in_words,
        )

    rate_text = value(fields.gst_rate)
    if (
        india
        and subtotal is not None
        and tax is not None
        and re.fullmatch(r"(?:100|[0-9]{1,2})(?:\.[0-9]{1,4})?\s*%", rate_text)
    ):
        rate = Decimal(rate_text.rstrip("%").strip())
        expected_tax = (subtotal * rate / 100).quantize(CENTS, rounding=ROUND_HALF_UP)
        rounding_allowance = CENTS * max(0, len(fields.line_items or []) - 1)
        if rate <= 100 and abs(tax - expected_tax) > rounding_allowance:
            arithmetic(
                "gst_rate_mismatch",
                "tax_amount",
                "Tax differs from the amount implied by the printed invoice GST rate.",
                fields.gst_rate, fields.subtotal, fields.tax_amount,
            )

    tax_parts = [
        amount for name in ("cgst", "sgst", "igst") if (amount := amounts[name]) is not None
    ]
    if tax_parts and tax is not None and sum(tax_parts, Decimal(0)) != tax:
        arithmetic(
            "tax_mismatch", "tax_amount", "GST components differ from the stated tax.",
            fields.tax_amount, fields.cgst, fields.sgst, fields.igst,
        )
    if india and amounts["igst"] and (amounts["cgst"] or amounts["sgst"]):
        flag("mixed_gst", "tax_amount", "IGST appears alongside a CGST or SGST charge.", "warning")
    policy = value(fields.line_rounding).lower()
    half_up = re.match(r"^half[- ]up\b", policy) is not None
    rounding = ROUND_HALF_UP if half_up else ROUND_HALF_EVEN
    line_ids: set[int] = set()
    line_totals = []
    for index, line in enumerate(fields.line_items or [], start=1):
        printed_id = re.match(
            r"^line\s*#?\s*(\d{1,9})\s*(?:[-:#)]|$)", value(line.description), re.I
        )
        if printed_id:
            identifier = int(printed_id.group(1))
            if identifier in line_ids:
                flag(
                    "duplicate_line",
                    f"line_items.{index}.description",
                    "The printed line number is repeated.",
                )
            line_ids.add(identifier)
        quantity = parse_quantity(value(line.quantity))
        price = parse_money(value(line.unit_price))
        check_currency(value(line.unit_price), f"line_items.{index}.unit_price")
        check_currency(value(line.total), f"line_items.{index}.total")
        line_total = parse_money(value(line.total))
        if quantity is None:
            flag(
                "invalid_quantity",
                f"line_items.{index}.quantity",
                "Quantity is missing or invalid.",
                "warning",
            )
        if quantity == 0:
            flag("zero_quantity", f"line_items.{index}.quantity", "Quantity is zero.", "warning")
        if price is None:
            flag(
                "invalid_money",
                f"line_items.{index}.unit_price",
                "Unit price is missing or invalid.",
                "warning",
            )
        if line_total is None:
            flag(
                "invalid_money",
                f"line_items.{index}.total",
                "Line total is missing or invalid.",
                "warning",
            )
        if any(amount is not None and amount < 0 for amount in (price, line_total)):
            flag(
                "negative_line", f"line_items.{index}", "Check the negative line amount.", "warning"
            )
        if line_total is not None:
            line_totals.append(line_total)
        if quantity is not None and price is not None and line_total is not None:
            with localcontext() as context:
                context.prec = 40
                expected_total = (quantity * price).quantize(CENTS, rounding=rounding)
            if expected_total != line_total:
                arithmetic(
                    "line_mismatch",
                    f"line_items.{index}.total",
                    "Quantity times price differs from the line total.",
                    line.quantity, line.unit_price, line.total,
                )
    if subtotal is not None and line_totals and len(line_totals) == len(fields.line_items or []):
        if sum(line_totals, Decimal(0)) != subtotal:
            arithmetic(
                "subtotal_mismatch", "subtotal", "Line totals differ from the stated subtotal.",
                fields.subtotal, *(line.total for line in fields.line_items or []),
            )
    if currency and not re.fullmatch(r"[A-Z]{3}", currency):
        flag("currency_format", "currency", "Use a three-letter currency code.", "warning")
        currency = ""
    return InvoiceFacts(
        normalize(gstin or vendor), normalize(number), total, invoice_date, currency, tuple(issues)
    )
