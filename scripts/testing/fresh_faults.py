"""Generate and score 40 newly designed financial fault invoices."""
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

import pymupdf

from app.extraction.providers import LocalProvider
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.extraction.workflow import run
from app.validation.invoice import validate

AMOUNTS = Decimal("0.01")
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
TESTS = (("rounding", 8), ("zero_qty", 7), ("negative_line", 7),
         ("currency_symbol", 6), ("gstin_state", 6), ("duplicate_line", 6))


def gstin(index, state):
    base = f"{state}ZZZAZ{index:04}Z1Z"
    weighted = [ALPHABET.index(char) * (1 + i % 2) for i, char in enumerate(base)]
    return base + ALPHABET[-sum(sum(divmod(number, 36)) for number in weighted) % 36]


def invoice(index, fault, variant):
    currency = "USD" if fault == "currency_symbol" and variant % 2 else "INR"
    printed_state = "Maharashtra" if fault != "gstin_state" or variant % 2 else "Karnataka"
    state_code = "27" if printed_state == "Maharashtra" else "29"
    if fault == "gstin_state":
        state_code = "29" if state_code == "27" else "27"
    line = [f"Line 01 - QA item {index}", "2", f"{15 + index}.00", f"{2 * (15 + index)}.00"]
    lines = [line]
    if fault == "rounding":
        line[1] = "0.5"
        line[2] = f"{16 + variant * 2}.01"
        amount = Decimal(line[1]) * Decimal(line[2])
        line[3] = str(amount.quantize(AMOUNTS, rounding=ROUND_HALF_EVEN))
        assert Decimal(line[3]) != amount.quantize(AMOUNTS, rounding=ROUND_HALF_UP)
        expected = {"line_mismatch"}
    elif fault == "zero_qty":
        line[1] = "0"
        line[3] = "0.00" if variant < 4 else line[2]
        expected = {"zero_quantity", "invalid_quantity"}
        if variant >= 4:
            expected.add("line_mismatch")
    elif fault == "negative_line":
        if variant < 3:
            line[1] = "-2"
        else:
            line[2] = "-" + line[2]
        line[3] = "-" + line[3]
        lines.append([f"Line 02 - Offsetting item {index}", "1", "200.00", "200.00"])
        expected = {"negative_line", "invalid_quantity"}
    elif fault == "currency_symbol":
        expected = {"currency_mismatch", "currency_symbol_mismatch"}
    elif fault == "gstin_state":
        expected = {"gstin_state_mismatch"}
    else:
        lines.append(list(line))
        expected = {"duplicate_line", "duplicate_line_item"}
    subtotal = sum(Decimal(row[3]) for row in lines)
    tax = (subtotal * Decimal(".18")).quantize(AMOUNTS, rounding=ROUND_HALF_UP) if currency == "INR" else Decimal("0.00")
    total = str(subtotal + tax)
    if fault == "currency_symbol":
        total = ("£" if currency == "USD" else "$") + total
    fields = {
        "vendor_name": "Synthetic QA Components", "invoice_number": f"QA2-{index:03}",
        "invoice_date": "2026-02-10", "due_date": "2026-03-10", "currency": currency,
        "vendor_gstin": gstin(index, state_code) if currency == "INR" else None,
        "subtotal": str(subtotal), "tax_amount": str(tax),
        "igst": str(tax) if currency == "INR" else None, "total": total,
    }
    return fields, lines, printed_state, expected


def extracted(text):
    return ExtractedValue(value=text, evidence=Evidence(page=1, snippet=text, confidence=1.0)) if text is not None else None


def main():
    output = Path(sys.argv[1])
    fresh = "--fresh" in sys.argv
    index = 200 if fresh else 0
    for name, count in TESTS:
        for i in range(5 if fresh else count):
            index += 1
            fields, lines, state, expected = invoice(index, name, i)
            if fresh:
                if name == "rounding":
                    lines[0][1] = "1.25"
                    lines[0][2] = f"{30 + i * 4}.02"
                    amount = Decimal(lines[0][1]) * Decimal(lines[0][2])
                    lines[0][3] = str(amount.quantize(AMOUNTS, rounding=ROUND_HALF_EVEN))
                    assert Decimal(lines[0][3]) != amount.quantize(AMOUNTS, rounding=ROUND_HALF_UP)
                if name == "duplicate_line":
                    lines[1][0] = f"Line #001: Different product {index}"
                if name == "gstin_state":
                    state = "Tamil Nadu"
                subtotal = sum(Decimal(row[3]) for row in lines)
                tax = (subtotal * Decimal(".18")).quantize(AMOUNTS, rounding=ROUND_HALF_UP) if fields["currency"] == "INR" else Decimal("0.00")
                fields.update(subtotal=str(subtotal), tax_amount=str(tax), total=str(subtotal + tax))
                if fields["igst"] is not None:
                    fields["igst"] = str(tax)
                if name == "currency_symbol":
                    fields["total"] = ("$" if fields["currency"] == "INR" else "EUR ") + fields["total"]
            labels = ("Vendor", "Invoice Number", "Invoice Date", "Due Date", "Currency", "GSTIN",
                      "Subtotal", "Tax Amount", "IGST", "Total")
            printed = ["INVOICE", f"Supplier state: {state}", "Document type: standard sale"]
            if name == "rounding":
                printed.append("Line rounding: half up to two places")
            printed.extend(f"{label}: {value}" for label, value in zip(labels, fields.values()) if value is not None)
            printed.append("Description | Qty | Unit Price | Amount")
            printed.extend(" | ".join(line) for line in lines)
            path = output / f"QA2-{index:03}.pdf"
            if not path.exists():
                with pymupdf.open() as pdf:
                    page = pdf.new_page()
                    page.insert_text((42, 48), "\n".join(printed), fontsize=12)
                    pdf.save(path, no_new_id=True)
            metadata = {
                "supplier_state": extracted(state),
                "line_rounding": extracted("half up to two places") if name == "rounding" else None,
            }
            metadata = {key: val for key, val in metadata.items() if key in InvoiceFields.model_fields}
            canonical = InvoiceFields(
                **metadata,
                **{name: extracted(value) for name, value in fields.items()},
                line_items=[LineItem(description=extracted(row[0]), quantity=extracted(row[1]),
                                       unit_price=extracted(row[2]), total=extracted(row[3])) for row in lines],
            )
            actual = run(path, "application/pdf", LocalProvider())["fields"]
            unchanged = actual.model_dump()
            canonical_codes = sorted({issue.code for issue in validate(canonical, "IN").issues})
            actual_codes = sorted({issue.code for issue in validate(actual, "IN").issues})
            assert actual.model_dump() == unchanged
            print(json.dumps({
                "id": path.stem, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "fault": name, "expected": sorted(expected), "canonical_codes": canonical_codes,
                "pipeline_codes": actual_codes, "canonical_detected": bool(expected.intersection(canonical_codes)),
                "pipeline_detected": bool(expected.intersection(actual_codes)),
                "expected_rows": len(lines), "extracted_rows": len(actual.line_items or []),
            }), flush=True)


if __name__ == "__main__":
    main()
