"""Report the frozen validation, OCR and live-provider hardening evaluations."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from score import FIELDS, markdown_table, ratio, read, scored_document  # noqa: E402

ROOT = Path("test_corpus")


def jsonl(path):
    return {row["id"]: row for row in map(json.loads, (ROOT / path).read_text(encoding="utf-8").splitlines())}


def validation_report():
    historical = jsonl("fresh-faults/results.jsonl")
    changed = jsonl("fresh-faults/after.jsonl")
    new_before = jsonl("validation-new30/before.jsonl")
    new_after = jsonl("validation-new30/after.jsonl")
    split = read(ROOT / "validation-split.json")
    assert len(set(split["dev"]) | set(split["holdout"])) == 40
    assert len(new_before) == len(new_after) == 30
    for first, second in ((historical, changed), (new_before, new_after)):
        assert first.keys() == second.keys()
        assert all(doc["sha256"] == second[ident]["sha256"] for ident, doc in first.items())
    reasons = {"rounding": "Existing rule ignored declared policy", "zero_qty": "Missing rule",
               "negative_line": "Missing rule", "currency_symbol": "Missing rule",
               "gstin_state": "Missing rule", "duplicate_line": "Missing rule"}
    misses = Counter(row["fault"] for row in historical.values() if not row["pipeline_detected"])
    assert sum(misses.values()) == 34
    assert all(row["canonical_detected"] == row["pipeline_detected"] for row in historical.values())
    lines = ["# Validation, OCR and Gemini hardening", "", "## Financial validation", "",
             "The historical misses reproduced on authored inputs. The old schema could not represent a declared rounding policy or supplier state, and the validator had no supplier-state comparison. No miss was attributable only to a field being null in extraction. The original tests describe an explicit half-up policy, standard-sale negative lines and repeated printed line IDs. Tests include valid rounding, legitimate shared currency symbols and repeated descriptions with distinct IDs.", "",
             *markdown_table(["Fault family", "Missed fixture IDs", "Missing rule", "Existing rule bug", "Extraction null", "Test error"],
                             [(fault, ", ".join(row["id"] for row in historical.values()
                                                 if row["fault"] == fault and not row["pipeline_detected"]),
                               count if reasons[fault] == "Missing rule" else 0,
                               count if fault == "rounding" else 0, 0, 0)
                              for fault, count in misses.items()] + [("Total", "34 fixtures", 26, 8, 0, 0)])]
    def stats(ids, before, after):
        return (
            f"{sum(before[ident]['pipeline_detected'] for ident in ids)}/{len(ids)}",
            f"{sum(after[ident]['pipeline_detected'] for ident in ids)}/{len(ids)}",
            f"{sum(after[ident]['canonical_detected'] for ident in ids)}/{len(ids)}",
        )
    lines += markdown_table(["Dataset", "Before PDF → validation", "After PDF → validation", "After authored fields"],
                           [("Dev", *stats(split["dev"], historical, changed)),
                            ("Holdout", *stats(split["holdout"], historical, changed)),
                            ("Fresh 30", *stats(list(new_before), new_before, new_after))])
    lines += ["The 20/20 split was frozen before editing the rules. Odd-numbered fixtures were used for dev and even-numbered fixtures for evaluation. Aggregate outcomes for the historical 40 were already available, so the evaluation partition is not a blind holdout. The 30 additional PDFs were generated and scored before production edits. They cover new values and cases in the same digital table renderer. All before/after pairs matched their original hashes.", "",
              "The validation harness checked that extracted values and evidence remained equal in the serialized model after validation. Rules issue flags and leave printed amounts intact. Unspecified rounding keeps half-even. Negative amounts and zero quantities are flagged for review. GSTIN is compared to an explicit supplier state rather than a buyer or shipping address. Duplicate warnings require a repeated printed line ID.", "",
              "[GST e-invoicing supplier-field specification](https://einvoice6.gst.gov.in/content/wp-content/uploads/2022/07/notification-60-central-tax-english-2020.pdf#page=5)", ""]
    return lines


def ocr_report():
    before = jsonl("ocr-preprocessing.jsonl")
    after = jsonl("ocr-production-after.jsonl")
    assert before.keys() == after.keys() and len(after) == 29
    lines = ["## Production OCR", "",
             "The automatic selector uses Tesseract word confidence weighted by recognized characters. It rejects candidates with less than 70% of the longest candidate's text. It attempts contrast, binarization, upscaling, EXIF and OSD orientation, deskew and a separately read masthead while the 16-second page budget permits. Digital text remains untouched.", "",
             *markdown_table(["Configuration", "Passed documents", "Exact reported evidence"],
                 [(label, f"{sum(row['pass'] for row in dataset)}/29",
                   f"{sum(row.get('evidence_ok', 0) for row in dataset)}/{sum(row.get('evidence_n', 0) for row in dataset)}")
                  for label, dataset in (("Before", [row["variants"]["baseline"] for row in before.values()]),
                                         ("Production after", list(after.values())))]),
             "This is a selected set of previously failing fixtures. It measures recovery on these inputs. Evidence denominators vary with the number of reported fields.", ""]
    remaining = []
    for ident, result in after.items():
        if result["pass"]:
            continue
        recovered = [name for name, variant in before[ident]["variants"].items() if variant["pass"]]
        reason = ("Confidence selection missed a previously successful " + ", ".join(recovered)
                  if recovered else "Unresolved recognition or classification in the tested variants")
        remaining.append((ident, reason, ", ".join(result.get("mismatches", [])) or result.get("kind") or result.get("error") or "unreported"))
    lines += markdown_table(["Remaining fixture", "Reason", "After evidence or type"], remaining)
    return lines


def checkpoints(manifest, result_dir):
    docs = read(ROOT / manifest)
    results = {}
    for doc in docs:
        path = ROOT / result_dir / "records" / (doc["id"] + ".json")
        results[doc["id"]] = read(path) if path.exists() else {}
    return docs, results


def provider_report():
    docs, current = checkpoints("gemini-100/manifest.json", "gemini-validation-100")
    variants, results = checkpoints("gemini-bucket-extension/manifest.json", "gemini-validation-buckets")
    if (ROOT / "gemini-fatura/manifest.json").exists():
        extra, extra_results = checkpoints("gemini-fatura/manifest.json", "gemini-validation-fatura")
        variants += extra
        results.update(extra_results)

    def view(group, records):
        actual, all_fields, external = 0, [], []
        completed = 0
        for doc in group:
            record = records[doc["id"]]
            ext = record.get("extraction") or {}
            if record.get("state") == "complete":
                completed += 1
            fields = [row for row in scored_document(doc, record)
                      if row["field"] in FIELDS and row["expected"] is not None]
            all_fields.extend(fields)
            if ext.get("provider") == "gemini" and record.get("state") == "complete":
                actual += 1
                external.extend(fields)
        return (len(group), completed, actual, ratio(sum(row["match"] for row in external), len(external)),
                ratio(sum(row["match"] for row in all_fields), len(all_fields)))

    old_docs, old = checkpoints("gemini-100/manifest.json", "gemini-100-final")
    fallback = [doc for doc in old_docs if (old[doc["id"]].get("extraction") or {}).get("provider") == "local"]
    assert len(fallback) == 15
    def outcome(record):
        ext = record.get("extraction") or {}
        return ext.get("outcome") or ext.get("provider") or record.get("state") or "unrun"
    lines = ["## Gemini benchmark and fallback reasons", "",
             "The live 100-document rerun used the same frozen synthetic invoices as the previous run. Bucket supplements use licensed synthetic HF invoices, generated receipts, one bilingual invoice and generated FATURA images. The FATURA reference covers only the explicitly annotated invoice numbers, totals and currencies. Combined accuracy includes local fallback results and counts unsuccessful extractions as misses. Gemini accuracy uses only completed Gemini records.", "",
             "[FATURA source dataset](https://huggingface.co/datasets/mathieu1256/FATURA2-invoices)", "",
             *markdown_table(["Bucket", "Files", "Completed", "Gemini", "Gemini exact", "Combined exact"],
                 [("Previous synthetic 100", *view(old_docs, old)), ("Current synthetic 100", *view(docs, current)),
                  *((mode, *view([row for row in docs if row["mode"] == mode], current)) for mode in ("digital", "scanned")),
                  *((label, *view([row for row in variants if row.get("audit_bucket") == label], results))
                    for label in ("FATURA", "HF", "receipts", "Hindi"))]),
             "Receipt routing uses local extraction when classified as a receipt. Small external buckets are descriptive. The Hindi bucket is one Hindi-English invoice and cannot establish Hindi-only accuracy. The four FATURA examples all routed locally as other, so their Gemini column has no denominator.", "",
             "The original 15 checkpoints all recorded the generic provider_unavailable outcome. Their request-level HTTP/parse cause was lost, so each original reason is unknown. The separate historical 503 probe cannot attribute any individual fallback. The observed rerun outcome comes from the new persisted reason field.", "",
             *markdown_table(["Original fallback ID", "Historical reason", "Same invoice on rerun"],
                 [(row["id"], "Unknown (provider_unavailable)", outcome(current[row["id"]])) for row in fallback])]
    reasons = Counter(outcome(record) for record in current.values()
                      if (record.get("extraction") or {}).get("provider") != "gemini")
    lines += markdown_table(["Reason on current 100", "Documents"], sorted(reasons.items()))
    lines += ["The adapter retries rate limits, timeouts, connection failures and selected transient server errors with exponential delay. It honors numeric Retry-After when the retry fits the request budget, for at most three attempts in 45 seconds. It persists sanitized reason codes and uses local extraction if Gemini fails.", ""]
    return lines


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    destination.write_text("\n".join(validation_report() + ocr_report() + provider_report()), encoding="utf-8")
