"""Prepare licensed and generated black-box QA documents without touching the database."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path("test_corpus")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from prepare import local_sample  # noqa: E402


def entry(path, source, kind, mode="digital", language="English", **fields):
    return dict(id=path.stem, file=path.relative_to(ROOT).as_posix(), source=source,
                kind=kind, mode=mode, language=language,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(), **fields)


def text_doc(path, title, lines, font="Helvetica"):
    pdf = Canvas(str(path), invariant=1)
    text = pdf.beginText(48, 760)
    text.setFont(font, 14)
    for line in [title, *lines]:
        text.textLine(line)
    pdf.drawText(text)
    pdf.save()


def main():
    (ROOT / "files").mkdir(parents=True, exist_ok=True)
    rows = []
    original = Path("benchmark_data")
    if (original / "manifest.json").exists():
        for doc in json.loads((original / "manifest.json").read_text(encoding="utf-8")):
            if doc["source"] != "katana-validation":
                continue
            source = original / doc["file"]
            if hashlib.sha256(source.read_bytes()).hexdigest() != doc["sha256"]:
                raise ValueError(f"External file changed: {doc['id']}")
            path = ROOT / "files" / ("katana-" + doc["id"] + source.suffix)
            shutil.copyfile(source, path)
            rows.append(entry(path, "Katana ML validation", "invoice", "scanned",
                              ground_truth=doc["ground_truth"]))
    for i in range(401, 493 + (49 - len(rows))):
        fault = {481: "total_mismatch", 482: "tax_mismatch", 483: "gstin_checksum"}.get(i)
        sample = local_sample(ROOT, i, "generated", receipt=461 <= i <= 480, fault=fault)
        path = ROOT / sample["file"]
        rows.append(entry(path, "Generated", "receipt" if 461 <= i <= 480 else "invoice",
                          sample["mode"], ground_truth=sample["ground_truth"],
                          reference_text=sample["reference_text"], fault=fault, pages=sample["pages"]))
    specs = [
        ("po", "PURCHASE ORDER", "purchase_order"),
        ("contract", "SERVICE AGREEMENT", "contract"),
        ("resume", "PROFESSIONAL PROFILE", "other"),
        ("brochure", "PRODUCT CATALOG", "other"),
    ]
    for key, title, kind in specs:
        for count in range(4):
            path = ROOT / "files" / f"{key}-{count}.pdf"
            text_doc(path, title, [f"Synthetic document {count + 1}", "Reference materials and services.", "Training sample only."])
            rows.append(entry(path, "Generated", kind))
    for i, suffix in enumerate((".png", ".jpg") * 3):
        source = ROOT / "files" / f"B{402 + 4*i}.pdf"
        # Raster sources were generated locally. Use the embedded image as a photo-style input.
        raw = PdfReader(source).pages[0].images[0].image.convert("RGB")
        if i % 2:
            raw = raw.rotate(12, fillcolor=(255,255,255))
        path = ROOT / "files" / f"photo-{i}{suffix}"
        raw.save(path)
        source_row = next(row for row in rows if row["file"] == source.relative_to(ROOT).as_posix())
        truth = dict(source_row["ground_truth"])
        if source_row.get("pages", 1) > 1:
            truth = {key: value for key, value in truth.items()
                     if key in {"vendor_name", "invoice_number", "invoice_date", "currency", "vendor_gstin"}}
        rows.append(entry(path, "Generated", "invoice", "photo", ground_truth=truth,
                          reference_text=source_row["reference_text"][:1]))
    font = Path("C:/Windows/Fonts/mangal.ttf")
    if font.exists():
        pdfmetrics.registerFont(TTFont("HindiQA", str(font)))
        path = ROOT / "files" / "hindi-brochure.pdf"
        text_doc(path, "सूचना पत्र", ["काल्पनिक नमूना", "परीक्षण के लिए"], "HindiQA")
        rows.append(entry(path, "Generated", "other", language="Hindi"))
    for name, content, expected in (
        ("invalid-type.pdf", b"Plain QA text saved with the wrong suffix", "reject"),
        ("empty.pdf", b"", "reject"),
        ("corrupt.pdf", b"%PDF-1.7\nMissing the catalog and end marker", "pipeline_reject"),
        ("plain.txt", b"An ordinary unsupported text file.", "reject"),
        ("oversize.pdf", b"%PDF-1.7\n", "reject"),
    ):
        path = ROOT / "files" / name
        path.write_bytes(content)
        if name == "oversize.pdf":
            with path.open("r+b") as file:
                file.truncate(60 * 1024 * 1024)
        rows.append(entry(path, "Generated", None, expected=expected))
    path = ROOT / "files" / "locked.pdf"
    writer = PdfWriter(clone_from=ROOT / "files" / "B401.pdf")
    writer.encrypt("synthetic-corpus-password")
    writer.write(path)
    rows.append(entry(path, "Generated", None, expected="pipeline_reject"))
    (ROOT / "manifest.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    transfer = ROOT / "files" / "slow-transfer.pdf"
    document = Canvas(str(transfer), pageCompression=1)
    document.drawImage(ImageReader(Image.effect_noise((1750, 1750), 85).convert("RGB")),
                       35, 40, width=500, height=500)
    document.drawString(40, 680, "Synthetic transfer fixture")
    document.save()
    for name in ("human-repeat-original.pdf", "human-repeat-alias.pdf"):
        shutil.copyfile(ROOT / "files" / "B408.pdf", ROOT / "files" / name)
    print(len(rows), "document fixtures")

if __name__ == "__main__":
    main()
