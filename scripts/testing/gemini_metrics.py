"""Score live Gemini results without mixing local fallback records."""
import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from score import FIELDS, markdown_table, ratio, read, scored_document  # noqa: E402


def scores(rows):
    known = [row for row in rows if row["expected"] is not None]
    absent = [row for row in rows if row["expected"] is None]
    exact = sum(row["match"] for row in known)
    hallucinated = sum(row["got"] is not None for row in absent)
    return ratio(exact, len(known)), ratio(hallucinated, len(absent)), exact / len(known) if known else None


def summarize(manifest, output, report, first=None):
    docs = read(manifest)
    observed = Counter()
    actual_docs = []
    all_rows = []
    for doc in docs:
        path = output / "records" / (doc["id"] + ".json")
        saved = read(path) if path.exists() else {}
        provider = (saved.get("extraction") or {}).get("provider")
        state = saved.get("state", "not_run")
        observed[(doc["mode"], state, provider or "unreported")] += 1
        if state == "complete" and provider == "gemini":
            actual_docs.append(doc)
            all_rows.extend(scored_document(doc, saved))
    if all_rows:
        with (output / "gemini-fields.csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(all_rows[0]))
            writer.writeheader()
            writer.writerows(all_rows)
    rows = [row for row in all_rows if row["field"] in FIELDS or row["expected"] is None]
    lines = [
        "# Live Gemini benchmark", "",
        "The requested model was gemini-3.5-flash-lite. The local key was set and the Google API preflight returned HTTP 200. The app used 100 frozen synthetic invoices: 50 digital and 50 scanned. Each group contains 25 GST and 25 other invoices.", "",
        "[Gemini model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)", "",
        f"Manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}.",
        "", "The first attempt was stopped after Google returned HTTP 400 for the provider's constrained decoder schema and the app fell back to local extraction. The fix uses JSON mode with the schema in the prompt, with strict schema and page-evidence checks in the app.", "",
        *markdown_table(["Mode", "Pipeline state", "Observed provider", "Documents"],
                        [(mode, state, provider, count) for (mode, state, provider), count in sorted(observed.items())]),
        f"Gemini produced **{len(actual_docs)}/{len(docs)}** completed extractions. The accuracy, hallucination and calibration tables include only completed Gemini records. Headline field accuracy uses the benchmark's header and aggregate line fields.", "",
    ]
    if first:
        originals = [read(first / "records" / (doc["id"] + ".json")) for doc in docs]
        successes = sum((item.get("extraction") or {}).get("provider") == "gemini" for item in originals)
        retries = [read(path) for path in (output / "retries").glob("*.json")]
        recovered = sum(item.get("provider") == "gemini" and item.get("status") != "failed" for item in retries)
        lines += [f"The first full pass recorded {successes}/{len(docs)} Gemini extractions. "
                  f"A single reprocess of {len(retries)} fallback records recovered {recovered}. "
                  "The benchmark preserves the original checkpoints. Some requests returned local fallback, "
                  "and a separate provider probe observed HTTP 503. The captured probe does not establish the "
                  "precise cause of every fallback.", ""]
    groups = [("All", rows, len(actual_docs))]
    for dimension, values in (("mode", ("digital", "scanned")), ("bucket", ("gst_invoice", "other_invoice"))):
        groups.extend((value, [row for row in rows if row[dimension] == value],
                       sum(doc[dimension] == value for doc in actual_docs)) for value in values)
    lines.extend(markdown_table(["Segment", "Gemini documents", "Known-present exact accuracy", "Known-absent hallucination"],
                                [(group, count, *scores(pool)[:2]) for group, pool, count in groups]))
    digital, scanned = (scores(group[1])[2] for group in groups[1:3])
    lines += [f"Digital minus scanned exact-match accuracy: **{100 * (digital-scanned):+.1f} percentage points**."
              if digital is not None and scanned is not None else "The scanned-versus-digital gap is unmeasured.",
              "", *markdown_table(["Field", "Exact accuracy", "Hallucination"],
                 [(field, *scores([row for row in rows if row["field"] == field])[:2]) for field in FIELDS])]
    calibration = []
    error_sum = measured = 0
    for label, check in (("Low (≤0.50)", lambda p: p <= .5),
                         ("Middle (>0.50 and <0.80)", lambda p: .5 < p < .8),
                         ("High (≥0.80)", lambda p: p >= .8)):
        band = [row for row in rows if row["expected"] is not None and row["confidence"] is not None
                and check(float(row["confidence"]))]
        count = len(band)
        exact = sum(row["match"] for row in band)
        confidence = sum(float(row["confidence"]) for row in band) / count if count else None
        calibration.append((label, count, f"{confidence:.1%}" if count else "—", ratio(exact, count)))
        if count:
            measured += count
            error_sum += count * abs(confidence - exact / count)
    lines += ["## Returned confidence", "",
              *markdown_table(["Band", "Scored fields", "Mean confidence", "Exact accuracy"], calibration),
              f"Three-bin expected calibration error: **{error_sum / measured:.1%}** across {measured} returned known-present fields."
              if measured else "Gemini confidence calibration is unmeasured.",
              "", "Missing fields have no confidence and are excluded from calibration. Empty bands cannot be compared. Hallucination measures corroborated application output for annotated absent fields. Field-level Wilson intervals are descriptive because fields within one document can be correlated.", ""]
    report.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--first", type=Path)
    args = parser.parse_args()
    summarize(args.manifest, args.output, args.report, args.first)
