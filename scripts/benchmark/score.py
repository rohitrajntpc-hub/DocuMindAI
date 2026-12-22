"""Evaluate frozen ground truth against actual API extraction and validation outputs."""

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path

FIELDS = (
    "vendor_name", "invoice_number", "invoice_date", "due_date", "subtotal", "tax_amount",
    "total", "currency", "vendor_gstin", "line_item_count", "line_item_totals",
)
OPTIONAL = ("cgst", "sgst", "igst", "payment_terms", "po_number")
MONEY = {"subtotal", "tax_amount", "total", "cgst", "sgst", "igst", "line_total"}
FAULTS = ("total_mismatch", "tax_mismatch", "gstin_checksum", "due_before_invoice")
FINANCIAL = set(FAULTS) | {"invalid_money", "line_mismatch", "subtotal_mismatch", "mixed_gst"}
FUZZY = 0.90


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def identifier(value):
    return "".join(char for char in unicodedata.normalize("NFKC", str(value)).casefold()
                   if char.isalnum())


def text(value):
    normalized = unicodedata.normalize("NFKC", str(value)).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in normalized).split())


def cash(value):
    value = re.sub(r"[\s$₹€£]", "", str(value))
    value = re.sub(r"^(?:INR|USD|MYR|IDR|EUR)|(?:INR|USD|MYR|IDR|EUR)$", "", value, flags=re.I)
    if re.fullmatch(r"-?\d+,\d{1,2}", value):
        value = value.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?", value):
        value = value.replace(",", "")
    try:
        decimal = Decimal(value)
        return decimal if decimal.is_finite() else None
    except InvalidOperation:
        return None


def iso_date(value, day_first):
    raw = str(value).strip()
    options = ("%d/%m/%Y", "%m/%d/%Y") if day_first else ("%m/%d/%Y", "%d/%m/%Y")
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", *options, "%d-%m-%Y", "%b %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def normalize(field, value, day_first):
    if value is None or value == "":
        return None
    if field in MONEY:
        return cash(value)
    if field in {"invoice_date", "due_date"}:
        return iso_date(value, day_first)
    if field in {"invoice_number", "vendor_gstin", "currency", "po_number"}:
        return identifier(value)
    if field == "line_item_totals":
        totals = tuple(cash(item) for item in value)
        return totals if all(item is not None for item in totals) else None
    if field == "line_item_count":
        return value
    return text(value)


def match(field, expected, got, day_first):
    if expected is None or got is None:
        return expected is None and got is None
    expected = normalize(field, expected, day_first)
    return expected is not None and expected == normalize(field, got, day_first)


def wilson(k, n):
    if n == 0:
        return None
    z = 1.959963984540054
    rate = k / n
    scale = 1 + z * z / n
    center = (rate + z * z / (2 * n)) / scale
    width = z * math.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / scale
    return max(0, center - width), min(1, center + width)


def ratio(k, n):
    limits = wilson(k, n)
    if limits is None:
        return "— (n=0)"
    return f"{k / n:.1%} ({k}/{n}; 95% CI {limits[0]:.1%}–{limits[1]:.1%})"


def metric(rows):
    known = [row for row in rows if row["expected"] is not None]
    predicted = [
        row for row in rows if row["completed"] and row["got"] is not None
    ]
    true = sum(row["match"] for row in known)
    return true, len(known), len(predicted)


def get_fields(extraction):
    raw = extraction.get("fields") or {}
    items = raw.get("line_items")
    values = {key: entry.get("value") if entry else None
              for key, entry in raw.items() if key != "line_items"}
    values["line_item_count"] = len(items) if items is not None else None
    values["line_item_totals"] = [
        (entry.get("total") or {}).get("value") for entry in items
    ] if items is not None else None
    return raw, values


def evidence_match(evidence, reference):
    if not reference:
        return None
    page = evidence.get("page")
    snippet = identifier(evidence.get("snippet") or "")
    return bool(snippet and isinstance(page, int) and 1 <= page <= len(reference)
                and snippet in identifier(reference[page - 1]))


def scored_document(manifest, result):
    extraction = result.get("extraction") or {}
    actual = result.get("state") == "complete"
    evidence, fields = get_fields(extraction)
    source = manifest["source"]
    expected_fields = manifest["ground_truth"]
    reference = manifest.get("reference_text")
    day_first = source != "katana-validation" and expected_fields.get("currency") == "INR"
    base = {
        "document_id": manifest["id"], "app_document_id": result.get("document_id"),
        "source": source, "bucket": manifest["bucket"], "mode": manifest["mode"],
        "pages": manifest["pages"], "provider": extraction.get("provider"),
        "state": result.get("state", "not_run"), "completed": actual,
    }
    rows = []
    for field in (*FIELDS, *OPTIONAL):
        if field not in expected_fields:
            continue
        expected = expected_fields[field]
        got = fields.get(field) if actual else None
        found_evidence = (evidence.get(field) or {}).get("evidence") or {}
        correct = actual and match(field, expected, got, day_first)
        rows.append(dict(base, field=field, expected=expected, got=got, match=correct,
                         confidence=found_evidence.get("confidence"),
                         evidence_match=evidence_match(found_evidence, reference)
                         if actual and got is not None and field not in {"line_item_count", "line_item_totals"}
                         else None))
    annotated_totals = expected_fields.get("line_item_totals")
    for i, expected in enumerate(annotated_totals or []):
        items = (evidence.get("line_items") or []) if actual else []
        entry = (items[i].get("total") or {}) if i < len(items) else {}
        got = entry.get("value")
        proof = entry.get("evidence") or {}
        rows.append(dict(base, field=f"line_total[{i + 1}]", expected=expected, got=got,
                         match=actual and match("line_total", expected, got, day_first),
                         confidence=proof.get("confidence"),
                         evidence_match=evidence_match(proof, reference) if got is not None else None))
    return rows


def markdown_table(columns, rows):
    return ["| " + " | ".join(columns) + " |", "|" + "|".join("---" for _ in columns) + "|",
            *("| " + " | ".join(map(str, row)) + " |" for row in rows), ""]


def table_fields(rows):
    output = []
    for field in FIELDS:
        subset = [row for row in rows if row["field"] == field]
        true, actual, predicted = metric(subset)
        absent = [row for row in subset if row["completed"] and row["expected"] is None]
        f1 = f"{2 * true / (actual + predicted):.1%}" if actual + predicted else "—"
        output.append((field, ratio(true, actual), ratio(true, predicted), ratio(true, actual),
                       f1, ratio(sum(row["match"] for row in absent), len(absent))))
    return markdown_table(["Field", "Exact", "Precision", "Recall", "F1", "Correct null"], output)


def segment_statistics(manifest, rows, results):
    ids = {doc["id"] for doc in manifest}
    batch = [row for row in rows if row["document_id"] in ids]
    main = [row for row in batch if row["field"] in FIELDS]
    good, present, _ = metric(main)
    nulls = [row for row in batch if row["expected"] is None and row["completed"]]
    proof = [row for row in batch if row["evidence_match"] is not None]
    completed = sum(results[ident].get("state") == "complete" for ident in ids)
    return len(ids), ratio(good, present), ratio(sum(not row["match"] for row in nulls), len(nulls)),         ratio(sum(row["evidence_match"] for row in proof), len(proof)), ratio(completed, len(ids))


def validation_tables(manifest, results, rows):
    by_id = defaultdict(dict)
    for row in rows:
        by_id[row["document_id"]][row["field"]] = row
    output = []
    state = {}
    for doc in manifest:
        result = results[doc["id"]]
        findings = result.get("findings", {})
        codes = {entry["code"] for entry in findings.get("issues", [])}
        state[doc["id"]] = (codes, findings.get("duplicates", []), findings.get("risk"))
    fault_docs = [doc for doc in manifest if doc.get("expected_fault") in FAULTS]
    hits = 0
    suspected = []
    for fault in FAULTS:
        subset = [doc for doc in fault_docs if doc["expected_fault"] == fault]
        detected = sum(fault in state[doc["id"]][0] for doc in subset)
        hits += detected
        output.append((fault, ratio(detected, len(subset))))
        for doc in subset:
            if fault not in {"total_mismatch", "tax_mismatch"} or fault in state[doc["id"]][0]:
                continue
            truth = doc["ground_truth"]
            if fault == "total_mismatch":
                corrected = cash(truth["subtotal"]) + cash(truth["tax_amount"])
                field = "total"
            else:
                corrected = sum((cash(truth[key]) for key in ("cgst", "sgst", "igst") if truth[key]), Decimal(0))
                field = "tax_amount"
            observed = by_id[doc["id"]][field]["got"]
            if observed is not None and cash(observed) == corrected and corrected != cash(truth[field]):
                suspected.append((doc["id"], field, truth[field], observed))
    clean = [doc for doc in manifest if doc["source"].endswith(("invoice", "replacement"))
             and doc["bucket"] != "receipt" and doc["expected_fault"] is None]
    eligible = [doc for doc in clean if state[doc["id"]][2] is not None]
    false_alarms = sum(bool(state[doc["id"]][0] & FINANCIAL) for doc in eligible)
    positives = [doc for doc in manifest if doc["expected_fault"] == "duplicate"]
    predictions = [doc for doc in manifest if state[doc["id"]][1]]
    detected = sum(bool(state[doc["id"]][1]) for doc in positives)
    return [
        *markdown_table(["Injected fault", "End-to-end detection"], output + [("Financial faults overall", ratio(hits, len(fault_docs)))]),
        f"Financial false-positive rate on clean validated invoices: **{ratio(false_alarms, len(eligible))}**. "
        f"Validation was observable for {ratio(len(eligible), len(clean))} eligible clean local invoices.", "",
        f"Business-duplicate precision: **{ratio(detected, len(predictions))}**. "
        f"Recall: **{ratio(detected, len(positives))}**. The API exposes matched invoice record IDs, so this is a document-warning metric.", "",
        f"Suspected silent correction candidates: **{len(suspected)}**. "
        "Matching the recomputed value is evidence for investigation. It does not establish the cause of the changed value.", "",
        *markdown_table(["Document", "Field", "Printed", "Extracted"], suspected),
    ], state


def failure_patterns(manifest, rows, results, state):
    failures = defaultdict(list)
    for row in rows:
        field = row["field"]
        if row["match"] or not row["completed"] or field not in FIELDS:
            continue
        pattern = ("Invented " if row["expected"] is None else "Missing " if row["got"] is None else "Wrong ") + field
        failures[pattern].append((row["document_id"], row["expected"], row["got"]))
    for item in manifest:
        ident = item["id"]
        expected = item["expected_fault"]
        observed = results[ident].get("state", "not_run")
        if observed != "complete":
            failures["Incomplete pipeline"].append((ident, "complete", observed))
        if expected in FAULTS and expected not in state[ident][0]:
            failures["Missed " + expected].append((ident, expected, sorted(state[ident][0])))
        if expected == "duplicate" and not state[ident][1]:
            failures["Missed business duplicate"].append((ident, item["duplicate_of"], None))
    return sorted(failures.items(), key=lambda entry: (-len(entry[1]), entry[0]))


def encode(value):
    return "null" if value is None else json.dumps(value, ensure_ascii=False).replace("|", "\\|")


def report(path, manifest, rows, results, run, digest):
    path.parent.mkdir(parents=True, exist_ok=True)
    count = len(manifest)
    states = Counter(record.get("state", "not_run") for record in results.values())
    providers = Counter(record.get("extraction", {}).get("provider") or "unreported" for record in results.values())
    reviewed = sum(record.get("extraction", {}).get("status") == "needs_review" for record in results.values())
    times = [record["seconds"] for record in results.values() if record.get("state") == "complete" and "seconds" in record]
    validation, state = validation_tables(manifest, results, rows)
    patterns = failure_patterns(manifest, rows, results, state)
    lines = [
        "# DocuMindAI baseline benchmark", "",
        f"Frozen manifest SHA-256: `{digest}`. Requested provider: **{run.get('requested_provider', 'unknown')}**.",
        "No benchmark-driven app or prompt changes were applied.", "",
        "## Pipeline reliability", "",
        *markdown_table(["Outcome", "Rate"], [(key, ratio(states[key], count)) for key in ("complete", "pipeline_failed", "timeout", "api_error", "not_run")]
                        + [("Manual review queue (needs_review)", ratio(reviewed, count))]
                        + [(f"Observed provider: {key}", ratio(providers[key], count)) for key in sorted(providers)]),
    ]
    if times:
        spread = 1.96 * statistics.stdev(times) / math.sqrt(len(times)) if len(times) > 1 else 0
        mean = statistics.mean(times)
        lines.extend([f"Mean API-observed elapsed time among completed documents: **{mean:.2f} s** "
                      f"(n={len(times)}, approximate 95% mean CI {max(0, mean-spread):.2f}–{mean+spread:.2f} s).", ""])
    lines.extend(["## Segmented extraction", "",
                  "Receipt and invoice scores stay separate. Small buckets have wide intervals and should be treated as directional. Fields within one document are correlated, so Wilson intervals over fields can be optimistic.", ""])
    for bucket in sorted({doc["bucket"] for doc in manifest}):
        subset = [doc for doc in manifest if doc["bucket"] == bucket]
        group_rows = [row for row in rows if row["bucket"] == bucket]
        lines.extend([f"### {bucket}", "",
                      *markdown_table(["Segment", "Documents", "Known-present exact", "Hallucination", "Evidence support", "Completed"],
                                      [("All", *segment_statistics(subset, group_rows, results))] + [
                                          (f"{key}: {value}", *segment_statistics(
                                              [doc for doc in subset if str(doc[key]) == value], group_rows, results))
                                          for key in ("source", "mode", "pages")
                                          for value in sorted({str(doc[key]) for doc in subset})]),
                      *table_fields(group_rows)])
        vendors = [row for row in group_rows if row["field"] == "vendor_name" and row["expected"] is not None]
        close = sum(bool(row["got"]) and SequenceMatcher(None, text(row["expected"]), text(row["got"]), autojunk=False).ratio() >= FUZZY for row in vendors)
        lines.extend([f"Vendor fuzzy accuracy at threshold {FUZZY:.2f}: **{ratio(close, len(vendors))}**.", "", "Confidence on scored, returned values", ""])
        groups = [
            ("Low (≤ 0.50)", lambda score: score <= .50),
            ("Middle (> 0.50 and < 0.80)", lambda score: .50 < score < .80),
            ("High (≥ 0.80)", lambda score: score >= .80),
        ]
        values = []
        for label, check in groups:
            pool = [row for row in group_rows if row["expected"] is not None and row["confidence"] is not None and check(float(row["confidence"]))]
            values.append((label, ratio(sum(row["match"] for row in pool), len(pool))))
        lines.extend(markdown_table(["Confidence bucket", "Exact accuracy"], values))
        lines.extend(["High/low calibration is unavailable when either confidence band is empty.", ""])
    receipt_docs = [doc for doc in manifest if doc["bucket"] == "receipt"]
    receipt_types = Counter(results[doc["id"]].get("extraction", {}).get("document_type") or "unreported"
                            for doc in receipt_docs)
    lines.extend(["## Interpretation limits", "",
                  "Synthetic layout, currency, and scan mode are partially associated by construction. Modality results do not isolate the effect of scanning.",
                  "Only the local provider was observed. Correct nulls do not establish low hallucination risk for Gemini or for unannotated fields.", "",
                  *markdown_table(["Classification of synthetic receipts", "Rate"],
                                  [(name, ratio(n, len(receipt_docs))) for name, n in sorted(receipt_types.items())])])
    lines.extend(["## Validation and business duplicates", "", *validation,
                  "## Largest observed failure patterns", ""])
    for number, (pattern, examples) in enumerate(patterns[:10], 1):
        lines.extend([f"### {number}. {pattern} ({len(examples)})", "",
                      *markdown_table(["Document", "Expected", "Got"],
                                      [(ident, encode(expected), encode(got)) for ident, expected, got in examples[:3]])])
    lines.extend(["## Most error-prone fields", ""])
    lines.extend(markdown_table(["Bucket", "Field", "Incorrect known-present values"],
                                [(bucket, field, ratio(n - correct, n))
                                 for bucket in sorted({doc["bucket"] for doc in manifest})
                                 for field, (correct, n, _) in sorted(
                                     ((field, metric([row for row in rows if row["bucket"] == bucket and row["field"] == field]))
                                      for field in FIELDS), key=lambda entry: (entry[1][0] - entry[1][1], entry[0]))]))
    lines.extend(["## Improvement ideas, ordered by likely impact", "",
                  "1. Design receipt-specific extraction and validation while preserving manual review for uncertain classifications.",
                  "2. Recover line items from coordinates so separated table columns remain associated.",
                  "3. Expand labeled field recognition for invoice numbers, vendors, due dates, and totals.",
                  "4. Introduce layout-aware OCR for rotated and multi-column scans.",
                  "5. Route unsupported layouts to an explicitly identified provider with a reported fallback.",
                  "6. Calibrate model confidence against held-out labeled fields and distinguish unavailable confidence.",
                  "7. Verify evidence against the claimed page and retain a reference snippet per value.",
                  "8. Gate validation on trustworthy source values and preserve the displayed money fields for review.",
                  "9. Track duplicate pair attribution and compare results against clean cross-vendor lookalikes.",
                  "10. Validate these ideas on an independent holdout and run a separately identified after benchmark.", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("benchmark_data/manifest.json"))
    parser.add_argument("--output", type=Path, default=Path("benchmark_results"))
    parser.add_argument("--report", type=Path, default=Path("docs/benchmark/BENCHMARK_REPORT.md"))
    args = parser.parse_args()
    digest = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    manifest = read(args.manifest)
    run = read(args.output / "run.json")
    if digest != run["manifest_sha256"]:
        parser.error("The run manifest hash does not match this corpus")
    results = {}
    rows = []
    for item in manifest:
        path = args.output / "records" / f"{item['id']}.json"
        saved = read(path) if path.exists() else {}
        results[item["id"]] = saved
        rows.extend(scored_document(item, saved))
    with (args.output / "results.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "expected": json.dumps(row["expected"], ensure_ascii=False),
                             "got": json.dumps(row["got"], ensure_ascii=False)})
    report(args.report, manifest, rows, results, run, digest)
    print(f"Scored {len(rows)} field observations across {len(manifest)} fixed documents")


if __name__ == "__main__":
    main()
