"""Create two standard Hindi-script samples using the installed Windows font."""

import io
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from corpus import ROOT, entry


def main():
    font_path = Path("C:/Windows/Fonts/Nirmala.ttc")
    font = ImageFont.truetype(str(font_path), 36)
    notice = Image.new("RGB", (900, 360), "white")
    ImageDraw.Draw(notice).multiline_text(
        (50, 50), "सूचना पत्र\nकाल्पनिक दस्तावेज़\nपरीक्षण के लिए", font=font, fill="black", spacing=18
    )
    image = ROOT / "files" / "hindi-notice.png"
    notice.save(image)
    pdf = ROOT / "files" / "bilingual-invoice.pdf"
    buffer = io.BytesIO()
    notice.save(buffer, "PNG")
    document = Canvas(str(pdf), invariant=1)
    labels = [
        "INVOICE", "Vendor: Fictitious Language Supplies", "Invoice Number: QA-LANG-01",
        "Date: 2025-09-12", "Subtotal: 100.00", "Tax Amount: 18.00", "Total: 118.00",
        "Currency: INR",
    ]
    for index, label in enumerate(labels):
        document.drawString(60, 745 - index * 22, label)
    document.drawImage(ImageReader(buffer), 60, 310, width=450, height=180)
    document.save()
    fixtures = [
        entry(image, "Generated", "other", "photo", "Hindi"),
        entry(pdf, "Generated", "invoice", "digital", "Hindi and English",
              reference_text=["\n".join(labels)], ground_truth={
                  "vendor_name": "Fictitious Language Supplies", "invoice_number": "QA-LANG-01",
                  "invoice_date": "2025-09-12", "subtotal": "100.00", "tax_amount": "18.00",
                  "total": "118.00", "currency": "INR",
              }),
    ]
    (ROOT / "language-manifest.json").write_text(
        json.dumps(fixtures, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
