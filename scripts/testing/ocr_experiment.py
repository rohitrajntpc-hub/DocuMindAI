"""Compare OCR preprocessing on the frozen failed fixtures without changing production defaults."""
import argparse
import hashlib
import mimetypes
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
from PIL import Image, ImageOps, ImageStat

from app.extraction.providers import LocalProvider
from app.extraction.text import ExtractionError, extract_text
from app.extraction.workflow import classify

VARIANTS = ("baseline", "contrast", "binarized", "upscaled", "deskew", "orientation", "layout")
INVOICE_TYPES = {"invoice", "receipt"}


def identifier(text):
    return "".join(char for char in text.casefold() if char.isalnum())


def deskew_angle(image):
    sample = image.copy()
    sample.thumbnail((600, 800))
    sample = ImageOps.invert(ImageOps.autocontrast(sample)).point(lambda n: 255 if n > 95 else 0)
    def score(angle):
        rotated = sample.rotate(angle, resample=Image.Resampling.BILINEAR)
        rows = rotated.resize((1, rotated.height), Image.Resampling.BOX).tobytes()
        return sum((a - b) ** 2 for a, b in zip(rows, rows[1:]))
    candidates = range(-15, 16)
    return max(candidates, key=lambda angle: (score(angle), -abs(angle)))


def otsu(image):
    histogram = image.histogram()
    count = sum(histogram)
    intensity = sum(i * pixels for i, pixels in enumerate(histogram))
    left_count = left_intensity = maximum = cutoff = 0
    for i, pixels in enumerate(histogram):
        left_count += pixels
        left_intensity += i * pixels
        right_count = count - left_count
        if left_count and right_count:
            delta = left_intensity / left_count - (intensity - left_intensity) / right_count
            variance = left_count * right_count * delta ** 2
            if variance > maximum:
                maximum, cutoff = variance, i
    return image.point(lambda n: 255 if n > cutoff else 0)


def run_tesseract(image, work, mode):
    image.save(work)
    command = ["tesseract", str(work), "stdout", "--psm", str(mode)]
    result = subprocess.run(command, capture_output=True, timeout=15)
    return result.stdout.decode("utf-8", "replace").strip()[:12000], result.returncode


def pages(path):
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as pdf:
            result = []
            for page in pdf:
                raster = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), colorspace=pymupdf.csGRAY)
                embedded = page.get_images()
                dpi = round(72 * embedded[0][2] / page.rect.width) if embedded else None
                result.append((Image.frombytes("L", (raster.width, raster.height), raster.samples), dpi))
            return result
    with Image.open(path) as image:
        dpi = image.info.get("dpi")
        return [(ImageOps.grayscale(ImageOps.exif_transpose(image)), round(dpi[0]) if dpi and dpi[0] > 1 else None)]


def preprocess(image, angle, orientation, variant, work):
    if variant == "contrast":
        image = ImageOps.autocontrast(image, cutoff=1)
    elif variant == "binarized":
        image = otsu(ImageOps.autocontrast(image))
    elif variant == "upscaled":
        size = tuple(round(side * 1.5) for side in image.size)
        image = image.resize(size, Image.Resampling.LANCZOS)
    elif variant in {"deskew", "layout"}:
        image = ImageOps.autocontrast(image.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=255))
    elif variant == "orientation" and orientation:
        image = image.rotate(-orientation, expand=True, fillcolor=255)
    if variant == "layout":
        # Read the masthead separately so multi-size headings are not dropped by full-page segmentation.
        header = image.crop((0, 0, image.width, round(image.height * .09)))
        title, _ = run_tesseract(header, work, 11)
        full, status = run_tesseract(image, work, 6)
        if status:
            raise RuntimeError("tesseract_error")
        return title + "\n" + full if title and identifier(title) not in identifier(full) else full
    text, status = run_tesseract(image, work, 6)
    if status:
        raise RuntimeError("tesseract_error")
    return text


def assess(doc, text_pages):
    kind = classify({"pages": text_pages})["document_type"]
    fields = LocalProvider().extract(text_pages).model_dump() if kind in INVOICE_TYPES else {}
    evidence = []
    for name, field in fields.items():
        if not field or name == "line_items":
            continue
        proof = field["evidence"]
        page = proof["page"]
        snippet = identifier(proof["snippet"])
        good = bool(snippet and 1 <= page <= len(doc["reference_text"])
                    and snippet in identifier(doc["reference_text"][page - 1]))
        evidence.append((name, good, field["value"]))
    faults = [name for name, good, _ in evidence if not good]
    gold = doc["ground_truth"]
    absent = [name for name, got in fields.items() if name in gold and gold[name] is None and got]
    known = [(name, text) for name, text in gold.items() if isinstance(text, str)]
    exact = sum(bool(fields.get(name)) and identifier(fields[name]["value"]) == identifier(gold) for name, gold in known)
    return {
        "pass": kind == doc["kind"] and not faults and not absent,
        "kind": kind, "mismatches": faults, "invented_fields": absent,
        "evidence_ok": len(evidence) - len(faults), "evidence_n": len(evidence),
        "exact": exact, "known": len(known),
    }


def compare(doc, root):
    path = root / doc["file"]
    meta = []
    inputs = pages(path)
    with TemporaryDirectory() as directory:
        work = Path(directory) / "ocr.png"
        prepared = []
        for image, dpi in inputs:
            angle = deskew_angle(image)
            osd, _ = run_tesseract(image, work, 0)
            match = re.search(r"Rotate:s*(d+)", osd)
            orientation = int(match.group(1)) if match else None
            meta.append({"pixels": image.size, "dpi": dpi, "angle": angle, "osd": orientation,
                         "contrast_stddev": round(ImageStat.Stat(image).stddev[0], 1)})
            prepared.append((image, angle, orientation))
        result = {}
        for variant in VARIANTS:
            try:
                text = (extract_text(path, "application/pdf" if path.suffix == ".pdf" else "image/jpeg")
                        if variant == "baseline" else
                        [preprocess(image, angle, orientation, variant, work)
                         for image, angle, orientation in prepared])
                result[variant] = assess(doc, text)
            except (ExtractionError, subprocess.SubprocessError, RuntimeError, OSError) as failure:
                result[variant] = {"pass": False, "error": type(failure).__name__}
        return {"id": doc["id"], "pages": meta, "variants": result}


def pipeline(doc, root):
    path = root / doc["file"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == doc["sha256"]
    try:
        text = extract_text(path, mimetypes.guess_type(path)[0] or "image/jpeg")
        return {"id": doc["id"], **assess(doc, text)}
    except ExtractionError as error:
        return {"id": doc["id"], "pass": False, "error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--pipeline-only", action="store_true")
    args = parser.parse_args()
    root = args.root
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    selected = []
    for doc in manifest:
        record = json.loads((root / "observations" / (doc["id"] + ".json")).read_text(encoding="utf-8"))
        if set(record["errors"]) & {"classification", "evidence_not_in_reference"}:
            selected.append(doc)
    assert len(selected) == 29
    evaluate = pipeline if args.pipeline_only else compare
    with ThreadPoolExecutor(args.workers) as pool:
        for row in pool.map(lambda doc: evaluate(doc, root), selected):
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
