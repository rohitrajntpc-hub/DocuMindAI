import re
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic
from typing import Self

import pymupdf
from PIL import Image, ImageOps, UnidentifiedImageError

from app.extraction.schema import LOW_CONFIDENCE

MAX_PAGES = 50
MAX_PAGE_CHARS = 12_000
MAX_IMAGE_PIXELS = 24_000_000
OCR_TIMEOUT = 8


class ExtractionError(Exception):
    pass


class OcrTimeout(ExtractionError):
    pass


@dataclass(frozen=True)
class OcrCandidate:
    text: str
    confidence: float
    characters: int
    amount_confidence: dict[str, float] = field(default_factory=dict)


class OcrText(str):
    amount_confidence: dict[str, float]

    def __new__(cls, text: str, amount_confidence: dict[str, float]) -> Self:
        result = super().__new__(cls, text)
        result.amount_confidence = amount_confidence
        return result

    def confidence_for(self, snippet: str) -> float:
        return min(
            (
                score for line, score in self.amount_confidence.items()
                if snippet in line or line in snippet
            ),
            default=1.0,
        )


NUMERIC_TOKEN = re.compile(r"^[($\u20ac\u00a3\u20b9+-]*\d[\d,.]*[%)]*\Z")


def _numeric_row(line: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    words = line.split()
    numbers = tuple(word for word in words if NUMERIC_TOKEN.fullmatch(word))
    prefix = tuple(word.casefold() for word in words[: words.index(numbers[0])]) if numbers else ()
    return prefix, numbers


def _ocr_text(selected: OcrCandidate, variants: list[OcrCandidate]) -> OcrText:
    rows: dict[tuple[str, ...], set[tuple[str, ...]]] = defaultdict(set)
    ambiguous: set[tuple[str, ...]] = set()
    for variant in variants:
        seen: set[tuple[str, ...]] = set()
        for line in variant.text.splitlines():
            prefix, numbers = _numeric_row(line)
            if not prefix:
                continue
            if prefix in seen:
                ambiguous.add(prefix)
            seen.add(prefix)
            rows[prefix].add(numbers)

    scores = dict(selected.amount_confidence)
    for line in selected.text.splitlines():
        prefix, _ = _numeric_row(line)
        if prefix and prefix not in ambiguous and len(rows[prefix]) > 1:
            scores[line] = min(scores.get(line, 1.0), LOW_CONFIDENCE - 0.01)
    return OcrText(selected.text, scores)


def _tesseract(path: Path, mode: int, timeout: float, *, tsv: bool = True) -> str:
    command = ["tesseract", str(path), "stdout", "--psm", str(mode)]
    if tsv:
        command.append("tsv")
    data = subprocess.run(command, check=True, capture_output=True, timeout=timeout)
    return data.stdout.decode("utf-8", errors="replace")


def _candidate(text: str) -> OcrCandidate:
    lines: dict[tuple[str, ...], list[tuple[str, float]]] = defaultdict(list)
    confidence_sum = 0.0
    characters = 0
    for line in text.splitlines()[1:]:
        cells = line.split("\t", 11)
        if len(cells) != 12 or cells[0] != "5" or not cells[11].strip():
            continue
        token = cells[11].strip()
        score = float(cells[10])
        if score < 0:
            continue
        lines[tuple(cells[1:5])].append((token, score))
        characters += len(token)
        confidence_sum += score * len(token)
    rows: list[str] = []
    amounts: dict[str, float] = {}
    for words in lines.values():
        row = " ".join(token for token, _ in words)
        rows.append(row)
        scores = [score / 100 for token, score in words if NUMERIC_TOKEN.fullmatch(token)]
        if scores:
            amounts[row] = min(amounts.get(row, 1.0), *scores)
    return OcrCandidate(
        "\n".join(rows)[:MAX_PAGE_CHARS], confidence_sum / max(1, characters), characters, amounts
    )


def _deskew(image: Image.Image) -> int:
    sample = image.copy()
    sample.thumbnail((420, 560))
    ink = ImageOps.invert(ImageOps.autocontrast(sample)).point(lambda n: 255 if n > 95 else 0)

    def alignment(angle: int) -> int:
        rotated = ink.rotate(angle, resample=Image.Resampling.BILINEAR)
        rows = rotated.resize((1, rotated.height), Image.Resampling.BOX).tobytes()
        return sum((left - right) ** 2 for left, right in zip(rows, rows[1:], strict=False))

    return max(range(-15, 16), key=lambda angle: (alignment(angle), -abs(angle)))


def _binarize(image: Image.Image) -> Image.Image:
    histogram = image.histogram()
    count = sum(histogram)
    total = sum(level * n for level, n in enumerate(histogram))
    left = weighted = cutoff = 0
    best = 0.0
    for level, n in enumerate(histogram):
        left += n
        weighted += level * n
        if left and left < count:
            right = count - left
            delta = weighted / left - (total - weighted) / right
            score = left * right * delta * delta
            if score > best:
                best, cutoff = score, level
    return image.point(lambda value: 255 if value > cutoff else 0)


def _choose(candidates: list[OcrCandidate]) -> OcrCandidate:
    most_text = max(result.characters for result in candidates)
    eligible = [result for result in candidates if result.characters >= 0.7 * most_text]
    return max(eligible, key=lambda result: (result.confidence, result.characters))


HEADING = re.compile(
    r"^(?:(?:payment|sales|purchase) )?receipt$|"
    r"^(?:(?:tax|commercial|sales|pro forma) )?invoice$|"
    r"^purchase order$|^(?:service )?(?:contract|agreement)$",
    re.I,
)


def _include_masthead(body: OcrCandidate, masthead: OcrCandidate) -> OcrCandidate:
    if not masthead.text or masthead.confidence < 85:
        return body
    title = masthead.text.splitlines()[0].strip()
    if not HEADING.fullmatch(title):
        return body
    body_lines = body.text.splitlines()[:8]
    if any(HEADING.fullmatch(line.strip()) for line in body_lines):
        return body
    count = body.characters + len(title.replace(" ", ""))
    title_count = count - body.characters
    confidence = (body.confidence * body.characters + masthead.confidence * title_count) / max(
        1, count
    )
    if confidence < body.confidence - 1:
        return body
    return OcrCandidate(
        (title + "\n" + body.text)[:MAX_PAGE_CHARS], confidence, count, body.amount_confidence
    )


def run_ocr(path: Path) -> str:
    deadline = monotonic() + 16.0
    candidates: list[OcrCandidate] = []
    last_error: subprocess.SubprocessError | OSError | None = None

    def recognize(image: Image.Image, work: Path, mode: int) -> OcrCandidate | None:
        nonlocal last_error
        remaining = deadline - monotonic()
        if remaining <= 0:
            return None
        image.save(work)
        try:
            return _candidate(_tesseract(work, mode, min(remaining, OCR_TIMEOUT)))
        except (OSError, subprocess.SubprocessError) as exc:
            last_error = exc
            return None

    with Image.open(path) as source:
        image = ImageOps.grayscale(source)
    with tempfile.TemporaryDirectory(prefix="documind-ocr-candidates-") as folder:
        work = Path(folder) / "candidate.png"
        baseline = recognize(image, work, 6)
        if baseline:
            candidates.append(baseline)

        remaining = deadline - monotonic()
        orientation = 0
        if remaining > 0:
            image.save(work)
            try:
                metadata = _tesseract(work, 0, min(2.0, remaining), tsv=False)
                angle = re.search(r"Rotate:\s*(90|180|270)\b", metadata)
                orientation = int(angle.group(1)) if angle else 0
            except (OSError, subprocess.SubprocessError):
                pass

        if monotonic() < deadline:
            oriented = (
                image.rotate(-orientation, expand=True, fillcolor=255) if orientation else image
            )
            contrast = ImageOps.autocontrast(oriented, cutoff=1)
            deskewed = contrast.rotate(
                _deskew(contrast), resample=Image.Resampling.BICUBIC, fillcolor=255
            )
            scale = min(1.5, (MAX_IMAGE_PIXELS / (image.width * image.height)) ** 0.5)
            variants = (
                (oriented, 6),
                (contrast, 6),
                (_binarize(contrast), 6),
                (deskewed, 6),
                (
                    oriented.resize(
                        tuple(max(1, int(n * scale)) for n in oriented.size),
                        Image.Resampling.LANCZOS,
                    ),
                    6,
                ),
            )
            for candidate_image, mode in variants:
                if monotonic() >= deadline:
                    break
                if candidate_image is image:
                    continue
                result = recognize(candidate_image, work, mode)
                if result:
                    candidates.append(result)

            header = deskewed.crop((0, 0, deskewed.width, max(1, deskewed.height // 11)))
            masthead = recognize(header, work, 11)
            if masthead and candidates:
                return _ocr_text(_include_masthead(_choose(candidates), masthead), candidates)

    if candidates:
        return _ocr_text(_choose(candidates), candidates)
    if isinstance(last_error, subprocess.TimeoutExpired) or monotonic() >= deadline:
        raise OcrTimeout("ocr_timeout") from last_error
    raise ExtractionError("ocr_unavailable") from last_error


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
                    if len(ocr_text) > len(text):
                        pages.append(ocr_text)
                        continue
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
