"""Generate the fixed synthetic corpus and combine it with eligible annotated inputs."""

import argparse
import hashlib
import sys
import json
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

CENT = Decimal("0.01")
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
FAULTS = ("total_mismatch", "tax_mismatch", "gstin_checksum", "due_before_invoice", "duplicate")


def money(number):
    return str(number.quantize(CENT, rounding=ROUND_HALF_UP))


def gstin(index):
    prefix = f"27ZZZAZ{index:04d}Z1Z"
    weighted = (ALPHABET.index(char) * (2 - position % 2)
                for position, char in enumerate(reversed(prefix)))
    checksum = sum(value // 36 + value % 36 for value in weighted)
    return prefix + ALPHABET[-checksum % 36]


def content(index, receipt=False, fault=None):
    rng = random.Random(79061 + index)
    issued = date(2025, 1, 2) + timedelta(days=index % 260)
    items = []
    for line in range(1 + (index * 7) % 15):
        quantity = rng.randint(1, 9)
        price = Decimal(rng.randrange(245, 5062)) / 100
        items.append((f"Supply {index:03d}-{line + 1:02d}", quantity, money(price),
                      money(quantity * price)))
    subtotal = sum((Decimal(item[3]) for item in items), Decimal(0))
    currency = ("USD" if index % 4 == 0 else "INR") if not receipt else ("MYR" if index <= 250 else "IDR")
    rate = Decimal(".18") if currency == "INR" else Decimal(".07")
    tax = (subtotal * rate).quantize(CENT, rounding=ROUND_HALF_UP)
    total = subtotal + tax
    first_gst = (tax / 2).quantize(CENT, rounding=ROUND_HALF_UP)
    parts = {"igst": money(tax)} if index % 2 else {"cgst": money(first_gst), "sgst": money(tax - first_gst)}
    if currency != "INR":
        parts = {}
    tax_id = gstin(index % 37 + 1) if currency == "INR" else None
    due = (issued + timedelta(days=15 + index % 30)).isoformat() if not receipt and index % 5 else None
    fields = {
        "vendor_name": f"Fictitious Nebula Supply {index % 37 + 1:02d}",
        "invoice_number": None if receipt else f"BEN-{1000 + 137 * index}",
        "invoice_date": issued.isoformat(),
        "due_date": due,
        "subtotal": money(subtotal),
        "tax_amount": money(tax),
        "total": money(total),
        "currency": currency,
        "vendor_gstin": tax_id,
        "line_item_count": len(items),
        "line_item_totals": [item[3] for item in items],
        "cgst": parts.get("cgst"),
        "sgst": parts.get("sgst"),
        "igst": parts.get("igst"),
        "po_number": None,
        "payment_terms": None,
    }
    if fault == "total_mismatch":
        fields["total"] = money(total + Decimal("13.77"))
    elif fault == "tax_mismatch":
        fields["tax_amount"] = money(tax + Decimal("2.23"))
        fields["total"] = money(total + Decimal("2.23"))
        if not parts:
            fields.update(currency="INR", vendor_gstin=gstin(index % 37 + 1), igst=money(tax))
    elif fault == "gstin_checksum":
        correct = gstin(index % 37 + 1)
        fields["vendor_gstin"] = correct[:-1] + ("1" if correct[-1] == "0" else "0")
        fields["currency"] = "INR"
    elif fault == "due_before_invoice":
        fields["due_date"] = (issued - timedelta(days=9)).isoformat()
    return fields, items


def layout(index, fields, items, receipt):
    template = index % 12
    width, height = (340, 630) if receipt and index <= 250 else (595, 792)
    margin = (32, 47, 61)[template % 3]
    right = width // 2 + 15
    multi = len(items) >= 5 and index % 5 == 0 and not receipt
    split = (items[: len(items) // 2], items[len(items) // 2 :]) if multi else (items,)
    pages = []
    headings = ("INVOICE", "TAX INVOICE", "Commercial Invoice", "INVOICE / ORIGINAL")
    labels = (
        ("Vendor", "Invoice Number", "Invoice Date", "Due Date", "Total"),
        ("Supplier", "Invoice ID", "Issued on", "Payment due", "Amount due"),
        ("Vendor Name", "Invoice No.", "Date", "Due Date", "Grand Total"),
        ("Sold by", "Invoice #", "Billing date", "Pay by", "Invoice Total"),
    )
    vendor, number, issued, due, total = labels[template % 4]
    for page_index, lines in enumerate(split):
        heading = "PAYMENT RECEIPT" if receipt else headings[template // 3]
        header = [(margin, 42, 21, heading)]
        if template in {2, 5, 8, 11}:
            header.append((width - 150, 42, 9, f"Page {page_index + 1} of {len(split)}"))
        meta = [
            (vendor, fields["vendor_name"]), (number, fields["invoice_number"]),
            (issued, fields["invoice_date"]), (due, fields["due_date"]),
            ("GSTIN", fields["vendor_gstin"]), ("Currency", fields["currency"]),
        ]
        if template in {1, 4, 7, 10}:
            meta = meta[2:4] + meta[:2] + meta[4:]
        for position, (label, value) in enumerate(meta):
            if value is None:
                continue
            paired = template >= 4 and not receipt
            x = right if paired and position % 2 else margin
            y = 83 + 20 * (position // 2 if paired else position)
            header.append((x, y, 11, f"{label}: {value}"))
        start = 166 if template >= 4 and not receipt else 224
        table = ("Description", "Qty", "Unit Price", "Amount")
        if template in {3, 8}:
            table = ("Product", "Units", "Rate", "Extended")
        for row, cells in enumerate((table, *lines)):
            y = start + row * 16
            if template in {0, 4, 7, 10}:
                header.append((margin, y, 10, " | ".join(map(str, cells))))
            else:
                points = (margin, int(width * .50), int(width * .60), int(width * .78))
                header.extend((x, y, 10, str(cell)) for x, cell in zip(points, cells, strict=True))
        if page_index == len(split) - 1:
            totals = [
                ("Subtotal", fields["subtotal"]), ("Tax Amount", fields["tax_amount"]),
                ("CGST", fields["cgst"]), ("SGST", fields["sgst"]), ("IGST", fields["igst"]),
                (total, fields["total"]),
            ]
            for position, (label, value) in enumerate((entry for entry in totals if entry[1] is not None)):
                x = right if template in {2, 3, 6, 9, 11} and not receipt else margin
                header.append((x, start + (len(lines) + 2 + position) * 17, 12, f"{label}: {value}"))
        pages.append(header)
    return (width, height), pages


def render(destination, size, pages, index, scanned):
    fonts = ("Helvetica", "Times-Roman", "Courier", "Helvetica-Bold")
    font = fonts[index % len(fonts)]
    width, height = size
    output = canvas.Canvas(str(destination), pagesize=size, invariant=1)
    for page in pages:
        if scanned:
            scale = 2
            image = Image.new("L", (width * scale, height * scale), 252)
            draw = ImageDraw.Draw(image)
            font_families = ("arial.ttf", "times.ttf", "cour.ttf") if sys.platform == "win32" else (
                "DejaVuSans.ttf", "DejaVuSerif.ttf", "DejaVuSansMono.ttf",
            )
            font_name = font_families[index % 3]
            for x, y, point, text in page:
                draw.text((x * scale, (y - point) * scale), text,
                          font=ImageFont.truetype(font_name, point * scale), fill=14)
            if index % 3 == 0:
                image = image.rotate(0.9 if index % 2 else -1.2, fillcolor=252).filter(ImageFilter.GaussianBlur(.55))
            output.drawImage(ImageReader(image), 0, 0, width=width, height=height)
        else:
            output.setStrokeColor(HexColor(("#365879", "#526f63", "#6b4f77")[index % 3]))
            if index % 4 != 3:
                output.line(30, height - 57, width - 30, height - 57)
            for x, y, point, text in page:
                output.setFont(font, point)
                output.drawString(x, height - y, text)
        output.showPage()
    output.save()


def local_sample(root, index, source, receipt=False, fault=None, duplicate_of=None):
    fields, items = content(duplicate_of if duplicate_of is not None else index, receipt, fault)
    size, pages = layout(index, fields, items, receipt)
    scanned = index % 4 in {2, 3} or receipt and index % 4 != 1
    ident = f"B{index:03d}"
    target = root / "files" / f"{ident}.pdf"
    render(target, size, pages, index, scanned)
    return dict(id=ident, file=target.relative_to(root).as_posix(), source=source,
                bucket="receipt" if receipt else "gst_invoice" if fields["currency"] == "INR" else "other_invoice",
                mode="scanned" if scanned else "digital", pages=len(pages), template=index % 12,
                ground_truth=fields, reference_text=["\n".join(line[3] for line in page) for page in pages],
                expected_fault=fault, duplicate_of=f"B{duplicate_of:03d}" if duplicate_of else None,
                sha256=hashlib.sha256(target.read_bytes()).hexdigest())


def make_manifest(root, fatura, katana):
    (root / "files").mkdir(parents=True, exist_ok=True)
    records = [local_sample(root, index, "local-invoice") for index in range(1, 101)]
    for start, end, external, name in ((101, 161, fatura, "fatura-replacement"),
                                       (161, 211, katana, "katana-replacement")):
        records.extend(external)
        records.extend(local_sample(root, index, name) for index in range(start + len(external), end))
    records.extend(local_sample(root, i, "sroie-replacement", receipt=True) for i in range(211, 251))
    records.extend(local_sample(root, i, "cord-replacement", receipt=True) for i in range(251, 281))
    for i in range(281, 301):
        fault = FAULTS[(i - 281) // 4]
        duplicate_id = i - 292 if fault == "duplicate" else None
        records.append(local_sample(root, i, "local-fault", fault=fault, duplicate_of=duplicate_id))
    if len(records) != 300 or len({row["sha256"] for row in records}) != 300:
        raise ValueError("Expected 300 distinct rendered input files")
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Prepared {len(records)} documents. Manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("benchmark_data"))
    parser.add_argument("--synthetic-only", action="store_true")
    args = parser.parse_args()
    if (args.root / "manifest.json").exists():
        parser.error("Manifest already frozen. Use a new --root for another corpus.")
    if args.synthetic_only:
        make_manifest(args.root, [], [])
    else:
        from datasets import acquire
        fatura, katana = acquire(args.root)
        make_manifest(args.root, fatura, katana)


if __name__ == "__main__":
    main()
