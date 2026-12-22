"""Acquire approved annotated sources without including their data in Git."""

import hashlib
import io
import json
from datetime import datetime
from urllib.parse import urlparse

import requests
from PIL import Image

FATURA = "https://zenodo.org/records/10371464/files/FATURA2.zip?download=1"
KATANA = "https://datasets-server.huggingface.co/rows"
KATANA_REPO = "katanaml-org/invoices-donut-data-v1"


def numeric_text(value):
    return isinstance(value, (str, int, float)) and bool(str(value).strip())


def katana_truth(annotation):
    parsed = json.loads(annotation)["gt_parse"]
    header = parsed.get("header") or next(
        (value for value in parsed.values() if isinstance(value, dict) and "invoice_no" in value), {}
    )
    summary = parsed.get("summary", {})
    fields = {}
    if numeric_text(header.get("invoice_no")):
        fields["invoice_number"] = str(header["invoice_no"])
    if header.get("invoice_date"):
        try:
            fields["invoice_date"] = datetime.strptime(header["invoice_date"], "%m/%d/%Y").date().isoformat()
        except ValueError:
            pass
    summary_keys = {
        "subtotal": ("total_net_worth", "net_worth", "subtotal"),
        "tax_amount": ("total_vat", "vat", "tax_amount"),
        "total": ("total_gross_worth", "gross_worth", "total"),
    }
    for key, options in summary_keys.items():
        source = next((summary[name] for name in options if numeric_text(summary.get(name))), None)
        if source is not None:
            fields[key] = str(source)
    items = parsed.get("items")
    if isinstance(items, list) and items and all(isinstance(item, dict) for item in items):
        fields["line_item_count"] = len(items)
        if all(numeric_text(item.get("gross_worth")) for item in items):
            fields["line_item_totals"] = [str(item["gross_worth"]) for item in items]
    return fields


def external_sample(root, index, source, original_id, fields, payload, reference=None):
    ident = f"B{index:03d}"
    with Image.open(io.BytesIO(payload)) as image:
        image.verify()
        suffix = {"JPEG": ".jpg", "PNG": ".png"}.get(image.format)
    if suffix is None or len(payload) > 25 * 1024 * 1024:
        raise ValueError("Unsupported image")
    path = root / "files" / (ident + suffix)
    path.write_bytes(payload)
    return dict(id=ident, file=path.relative_to(root).as_posix(), source=source,
                original_id=original_id, bucket="other_invoice", mode="scanned", pages=1,
                ground_truth=fields, reference_text=reference, expected_fault=None, duplicate_of=None,
                sha256=hashlib.sha256(payload).hexdigest())


def katana(root):
    records = []
    with requests.Session() as session:
        for offset in range(0, 50, 10):
            try:
                query = dict(dataset=KATANA_REPO, config="default", split="validation",
                             offset=offset, length=10)
                response = session.get(KATANA, params=query, timeout=(8, 20))
                response.raise_for_status()
                for row in response.json()["rows"]:
                    entry = row["row"]
                    fields = katana_truth(entry["ground_truth"])
                    address = entry["image"]["src"]
                    if not fields or urlparse(address).hostname != "datasets-server.huggingface.co":
                        continue
                    try:
                        image = session.get(address, timeout=(8, 20))
                        image.raise_for_status()
                        record = external_sample(root, 161 + len(records), "katana-validation",
                                                 row["row_idx"], fields, image.content)
                    except (requests.RequestException, OSError, ValueError):
                        continue
                    if all(existing["sha256"] != record["sha256"] for existing in records):
                        records.append(record)
            except (requests.RequestException, OSError, KeyError, ValueError) as exc:
                if not records or offset >= 40:
                    return records, f"Rows access or normalization failed ({type(exc).__name__})."
    return records, f"Acquired {len(records)}/50 eligible validation rows."


def fatura_probe():
    try:
        with requests.get(FATURA, headers={"Range": "bytes=-65536"}, timeout=(8, 15), stream=True) as reply:
            reply.raise_for_status()
            return ("Publisher answered the range probe without ingestible original semantic annotations "
                    f"(HTTP {reply.status_code}).")
    except requests.RequestException as exc:
        return f"Publisher archive probe failed ({type(exc).__name__})."


def acquire(root):
    (root / "files").mkdir(parents=True, exist_ok=True)
    note_a = fatura_probe()
    rows_b, note_b = katana(root)
    info = {
        "FATURA": {"count": 0, "note": note_a},
        "Katana": {"count": len(rows_b), "note": note_b},
    }
    (root / "acquisition.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info), flush=True)
    return [], rows_b
