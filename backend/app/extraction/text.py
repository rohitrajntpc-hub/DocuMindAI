import subprocess
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PAGES = 50
MAX_PAGE_CHARS = 12_000
MAX_IMAGE_PIXELS = 24_000_000
OCR_TIMEOUT = 8


class ExtractionError(Exception):
    pass


class OcrTimeout(ExtractionError):
    pass


def run_ocr(path: Path) -> str:
    try:
        data = subprocess.run(
            ["tesseract", str(path), "stdout", "--psm", "6"],
            check=True,
            capture_output=True,
            timeout=OCR_TIMEOUT,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrTimeout("ocr_timeout") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise ExtractionError("ocr_unavailable") from exc
    return data.stdout.decode("utf-8", errors="replace").strip()[:MAX_PAGE_CHARS]


def extract_pdf(path: Path) -> list[str]:
    try:
        with (
            pymupdf.open(path) as pdf,
            tempfile.TemporaryDirectory(prefix="documind-ocr-") as folder,
        ):
            if pdf.needs_pass:
                raise ExtractionError("encrypted_pdf")
            if not 1 <= len(pdf) <= MAX_PAGES:
                raise ExtractionError("page_limit")
            pages = []
            for page in pdf:
                text = str(page.get_text()).strip()
                if len(text) < 40:
                    scale = min(2.0, (MAX_IMAGE_PIXELS / max(1, page.rect.get_area())) ** 0.5)
                    if scale < 0.3:
                        raise ExtractionError("image_limit")
                    image = Path(folder) / "page.png"
                    page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(image)
                    ocr_text = run_ocr(image)
                    text = ocr_text if len(ocr_text) > len(text) else text
                pages.append(text[:MAX_PAGE_CHARS])
            return pages
    except (pymupdf.FileDataError, OSError, ValueError) as exc:
        raise ExtractionError("invalid_pdf") from exc


def extract_text(path: Path, mime: str) -> list[str]:
    if mime == "application/pdf":
        return extract_pdf(path)
    try:
        with (
            Image.open(path) as image,
            tempfile.TemporaryDirectory(prefix="documind-ocr-") as folder,
        ):
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ExtractionError("image_limit")
            prepared = Path(folder) / "image.png"
            ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(image))).save(prepared)
            return [run_ocr(prepared)]
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ExtractionError("invalid_image") from exc
