# Deterministic benchmark fixes

The after run reused the frozen baseline manifest and a new organization. Both reports record local API, OCR, extraction and validation outputs. The first after attempt was stopped after OCR errors under concurrent load; its 30 saved checkpoints remain in benchmark_results/after (11 completed, 11 failed, eight pending). The first complete after run is in benchmark_results/verified-after, with [its report](FIRST_AFTER_REPORT.md) retained. It revealed that title-less invoices could be rejected by the stricter classifier. The final run is in benchmark_results/final-after. Both complete reruns used OMP_THREAD_LIMIT=1. Elapsed times across runs are not a controlled comparison. No Gemini key was available for the requested 100-document run, so it was skipped.

## Baseline misses and their causes

| Document | Injected fault | What the baseline API exposed |
|---|---|---|
| B281 | Total mismatch | Invoice recognized, but `Amount due` was not parsed. Total was null and the existing required-field issue fired. |
| B282 | Total mismatch | `Commercial Invoice` fell to other. Invoice extraction and validation did not execute. |
| B286 | Tax mismatch | The OCR text had an invoice ID and billing totals, but no usable heading. Classification fell to other. |
| B293 | Due before invoice | The text had `Issued on` and `Payment due`. Both extracted dates were null. |
| B294 | Due before invoice | Commercial invoice was classified as other. OCR also put both date labels on a single line. |
| B295 | Due before invoice | Commercial invoice was classified as other. OCR also put billing date and pay-by labels on a single line. |

All four injected bad GSTINs were already detected at baseline. The validator still requires evidence to claim a mismatch. It now records affected missing inputs independently.

| Duplicate | Baseline cause |
|---|---|
| B297 and B005 | Distinct file hashes. Supplier wording and Invoice ID were present in extracted text but omitted from the parsed identity. |
| B298 and B006 | Distinct hashes. The earlier commercial invoice fell to other. OCR joined neighboring labels in both samples, and the later scan misread its GSTIN. |
| B299 and B007 | Distinct hashes. Adjacent labels were absorbed into vendor and date values or lost as fields. The later scan also returned a different, invalid GSTIN. |
| B300 and B008 | Baseline already found the duplicate. |

This is tenant-scoped. Exact hashes still match and the fallback requires the normalized name, invoice number, date, currency and amount. Conflicting valid GSTINs block the name fallback. A corroborated result with uncertain GSTIN is marked potential.

## Title-less invoice regression

The first complete rerun classified all 49 Katana images as other. A worker OCR trace of B161 showed an invoice-number label and a date-of-issue label but no standalone heading. The final classifier accepts this corroborated metadata while giving explicit receipt headings precedence. An independently generated regression fixture reproduced the issue before the fix.

## Digital receipt trace

B213 has a readable PDF text layer. The worker's PDF extractor returned `PAYMENT RECEIPT`, supplier, date, line columns and `Amount due: 1447.52`. The baseline API classified it as `receipt` and returned `manual_review` with all fields null. The invoice-only extraction branch discarded the text. The fixed receipt branch extracts locally and retains manual review. The rerun returned total 1447.52, page 1 evidence, and needs_review. This did not require a generator change.

## Before and after

| Metric | Baseline | After |
|---|---|---|
| GST invoices exact | 34.0% (506/1490; 95% CI 31.6%–36.4%) | 79.3% (1181/1490; 95% CI 77.1%–81.2%) |
| Other invoices exact | 61.9% (441/712; 95% CI 58.3%–65.4%) | 68.8% (490/712; 95% CI 65.3%–72.1%) |
| Receipts exact | 34.6% (194/560; 95% CI 30.8%–38.7%) | 50.7% (284/560; 95% CI 46.6%–54.8%) |
| Digital receipts exact | 0.0% (0/136; 95% CI 0.0%–2.7%) | 75.0% (102/136; 95% CI 67.1%–81.5%) |
| GST invoices hallucination | 0.0% (0/535; 95% CI 0.0%–0.7%) | 0.0% (0/535; 95% CI 0.0%–0.7%) |
| Other invoices hallucination | 0.0% (0/266; 95% CI 0.0%–1.4%) | 0.0% (0/266; 95% CI 0.0%–1.4%) |
| Receipts hallucination | 0.0% (0/560; 95% CI 0.0%–0.7%) | 0.0% (0/560; 95% CI 0.0%–0.7%) |
| total_mismatch | 50.0% (2/4; 95% CI 15.0%–85.0%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| tax_mismatch | 75.0% (3/4; 95% CI 30.1%–95.4%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| gstin_checksum | 100.0% (4/4; 95% CI 51.0%–100.0%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| due_before_invoice | 25.0% (1/4; 95% CI 4.6%–69.9%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| Financial faults overall | 62.5% (10/16; 95% CI 38.6%–81.5%) | 100.0% (16/16; 95% CI 80.6%–100.0%) |
| complete | 100.0% (300/300; 95% CI 98.7%–100.0%) | 100.0% (300/300; 95% CI 98.7%–100.0%) |
| pipeline_failed | 0.0% (0/300; 95% CI 0.0%–1.3%) | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| timeout | 0.0% (0/300; 95% CI 0.0%–1.3%) | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| api_error | 0.0% (0/300; 95% CI 0.0%–1.3%) | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| Financial false positives | 32.8% (45/137; 95% CI 25.5%–41.1%) | 19.9% (32/161; 95% CI 14.4%–26.7%) |
| Duplicate precision | 100.0% (1/1; 95% CI 20.7%–100.0%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| Duplicate recall | 25.0% (1/4; 95% CI 4.6%–69.9%) | 100.0% (4/4; 95% CI 51.0%–100.0%) |

See the [baseline report](BENCHMARK_REPORT.md) and [after report](AFTER_REPORT.md) for full per-field metrics and calibration. Injected fault and duplicate groups are small. Treat confidence intervals as descriptive and use independent documents for further evaluation.

## After outcomes on the fault fixtures

| ID | Expected finding | Observed |
|---|---|---|
| B281 | total_mismatch | Detected |
| B282 | total_mismatch | Detected |
| B283 | total_mismatch | Detected |
| B284 | total_mismatch | Detected |
| B285 | tax_mismatch | Detected |
| B286 | tax_mismatch | Detected |
| B287 | tax_mismatch | Detected |
| B288 | tax_mismatch | Detected |
| B289 | gstin_checksum | Detected |
| B290 | gstin_checksum | Detected |
| B291 | gstin_checksum | Detected |
| B292 | gstin_checksum | Detected |
| B293 | due_before_invoice | Detected |
| B294 | due_before_invoice | Detected |
| B295 | due_before_invoice | Detected |
| B296 | due_before_invoice | Detected |
| B297 | duplicate | Detected |
| B298 | duplicate | Detected |
| B299 | duplicate | Detected |
| B300 | duplicate | Detected |

## Regression verification

The new tests failed before their respective fixes. Full backend suites passed on the five successive revisions with 353, 354, 355, 356, and 357 tests. The final frontend suite passed 50 tests and Chrome Playwright passed 7. Ruff and mypy passed on the final source. The worker reported both Gemini key and model unset.

## Independent checkpoint re-score

The scorer ran again on separate copies of the saved baseline and final after records. Each run scored 6,336 field observations on the same 300 documents. The original report and checkpoint files were preserved.

| Regression | Baseline | Final after | Verified scope |
| --- | ---: | ---: | --- |
| Injected financial faults detected | 10/16 | 16/16 | All six earlier misses are covered. The after set still has 32/161 clean documents with predefined financial false positives. |
| Duplicate warnings on positive cases | 1/4 | 4/4 | Observed document-level recall on four labeled positive cases. |
| Exact digital receipt fields | 0/136 | 102/136 | The all-null receipt path is fixed. 34 field comparisons remain incorrect across the 17 digital receipts. |

The follow-up 100-document Gemini run was skipped after checking that the key was absent in PowerShell, local .env and the QA worker. There are no Gemini field-accuracy, hallucination, calibration or scanned-versus-digital results for this run.
