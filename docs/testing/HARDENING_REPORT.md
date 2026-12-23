# Validation, OCR and Gemini hardening

## Financial validation

The historical misses reproduced on authored inputs. The old schema could not represent a declared rounding policy or supplier state, and the validator had no supplier-state comparison. No miss was attributable only to a field being null in extraction. The original tests describe an explicit half-up policy, standard-sale negative lines and repeated printed line IDs. Tests include valid rounding, legitimate shared currency symbols and repeated descriptions with distinct IDs.

| Fault family | Missed fixture IDs | Missing rule | Existing rule bug | Extraction null | Test error |
|---|---|---|---|---|---|
| rounding | QA2-001, QA2-002, QA2-003, QA2-004, QA2-005, QA2-006, QA2-007, QA2-008 | 0 | 8 | 0 | 0 |
| zero_qty | QA2-009, QA2-010, QA2-011, QA2-012 | 4 | 0 | 0 | 0 |
| negative_line | QA2-019, QA2-020, QA2-021, QA2-022 | 4 | 0 | 0 | 0 |
| currency_symbol | QA2-023, QA2-024, QA2-025, QA2-026, QA2-027, QA2-028 | 6 | 0 | 0 | 0 |
| gstin_state | QA2-029, QA2-030, QA2-031, QA2-032, QA2-033, QA2-034 | 6 | 0 | 0 | 0 |
| duplicate_line | QA2-035, QA2-036, QA2-037, QA2-038, QA2-039, QA2-040 | 6 | 0 | 0 | 0 |
| Total | 34 fixtures | 26 | 8 | 0 | 0 |

| Dataset | Before PDF → validation | After PDF → validation | After authored fields |
|---|---|---|---|
| Dev | 3/20 | 20/20 | 20/20 |
| Holdout | 3/20 | 20/20 | 20/20 |
| Fresh 30 | 4/30 | 30/30 | 30/30 |

The 20/20 split was frozen before editing the rules. Odd-numbered fixtures were used for dev and even-numbered fixtures for evaluation. Aggregate outcomes for the historical 40 were already available, so the evaluation partition is not a blind holdout. The 30 additional PDFs were generated and scored before production edits. They cover new values and cases in the same digital table renderer. All before/after pairs matched their original hashes.

The validation harness checked that extracted values and evidence remained equal in the serialized model after validation. Rules issue flags and leave printed amounts intact. Unspecified rounding keeps half-even. Negative amounts and zero quantities are flagged for review. GSTIN is compared to an explicit supplier state rather than a buyer or shipping address. Duplicate warnings require a repeated printed line ID.

[GST e-invoicing supplier-field specification](https://einvoice6.gst.gov.in/content/wp-content/uploads/2022/07/notification-60-central-tax-english-2020.pdf#page=5)

## Production OCR

The automatic selector uses Tesseract word confidence weighted by recognized characters. It rejects candidates with less than 70% of the longest candidate's text. It attempts contrast, binarization, upscaling, EXIF and OSD orientation, deskew and a separately read masthead while the 16-second page budget permits. Digital text remains untouched.

| Configuration | Passed documents | Exact reported evidence |
|---|---|---|
| Before | 0/29 | 161/179 |
| Production after | 13/29 | 218/231 |

This is a selected set of previously failing fixtures. It measures recovery on these inputs. Evidence denominators vary with the number of reported fields.

| Remaining fixture | Reason | After evidence or type |
|---|---|---|
| B407 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B410 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B419 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B431 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B434 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B443 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B446 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B455 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B458 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B463 | Confidence selection missed a previously successful layout | other |
| B474 | Confidence selection missed a previously successful layout | other |
| B482 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| B491 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| photo-1 | Unresolved recognition or classification in the tested variants | other |
| photo-2 | Unresolved recognition or classification in the tested variants | vendor_gstin |
| photo-5 | Unresolved recognition or classification in the tested variants | vendor_gstin |

## Gemini benchmark and fallback reasons

The live 100-document rerun used the same frozen synthetic invoices as the previous run. Bucket supplements use licensed synthetic HF invoices, generated receipts, one bilingual invoice and generated FATURA images. The FATURA reference covers only the explicitly annotated invoice numbers, totals and currencies. Combined accuracy includes local fallback results and counts unsuccessful extractions as misses. Gemini accuracy uses only completed Gemini records.

[FATURA source dataset](https://huggingface.co/datasets/mathieu1256/FATURA2-invoices)

| Bucket | Files | Completed | Gemini | Gemini exact | Combined exact |
|---|---|---|---|---|---|
| Previous synthetic 100 | 100 | 100 | 85 | 98.1% (856/873; 95% CI 96.9%–98.8%) | 95.6% (985/1030; 95% CI 94.2%–96.7%) |
| Current synthetic 100 | 100 | 100 | 91 | 98.4% (924/939; 95% CI 97.4%–99.0%) | 98.0% (1009/1030; 95% CI 96.9%–98.7%) |
| digital | 50 | 50 | 45 | 99.8% (465/466; 95% CI 98.8%–100.0%) | 99.0% (511/516; 95% CI 97.8%–99.6%) |
| scanned | 50 | 50 | 46 | 97.0% (459/473; 95% CI 95.1%–98.2%) | 96.9% (498/514; 95% CI 95.0%–98.1%) |
| FATURA | 4 | 4 | 0 | — (n=0) | 0.0% (0/12; 95% CI 0.0%–24.2%) |
| HF | 4 | 4 | 4 | 100.0% (24/24; 95% CI 86.2%–100.0%) | 100.0% (24/24; 95% CI 86.2%–100.0%) |
| receipts | 4 | 4 | 0 | — (n=0) | 62.5% (20/32; 95% CI 45.3%–77.1%) |
| Hindi | 1 | 1 | 1 | 100.0% (7/7; 95% CI 64.6%–100.0%) | 100.0% (7/7; 95% CI 64.6%–100.0%) |

Receipt routing uses local extraction when classified as a receipt. Small external buckets are descriptive. The Hindi bucket is one Hindi-English invoice and cannot establish Hindi-only accuracy. The four FATURA examples all routed locally as other, so their Gemini column has no denominator.

The original 15 checkpoints all recorded the generic provider_unavailable outcome. Their request-level HTTP/parse cause was lost, so each original reason is unknown. The separate historical 503 probe cannot attribute any individual fallback. The observed rerun outcome comes from the new persisted reason field.

| Original fallback ID | Historical reason | Same invoice on rerun |
|---|---|---|
| G617 | Unknown (provider_unavailable) | gemini |
| G623 | Unknown (provider_unavailable) | gemini |
| G626 | Unknown (provider_unavailable) | gemini |
| G627 | Unknown (provider_unavailable) | gemini |
| G642 | Unknown (provider_unavailable) | gemini |
| G643 | Unknown (provider_unavailable) | gemini |
| G646 | Unknown (provider_unavailable) | gemini |
| G665 | Unknown (provider_unavailable) | gemini |
| G668 | Unknown (provider_unavailable) | gemini |
| G696 | Unknown (provider_unavailable) | gemini |
| G704 | Unknown (provider_unavailable) | gemini |
| G712 | Unknown (provider_unavailable) | gemini |
| G716 | Unknown (provider_unavailable) | gemini |
| G784 | Unknown (provider_unavailable) | gemini |
| G788 | Unknown (provider_unavailable) | gemini |

| Reason on current 100 | Documents |
|---|---|
| provider_rate_limit | 7 |
| provider_transport_error | 1 |
| provider_unavailable | 1 |

The adapter retries rate limits, timeouts, connection failures and selected transient server errors with exponential delay. It honors numeric Retry-After when the retry fits the request budget, for at most three attempts in 45 seconds. It persists sanitized reason codes and uses local extraction if Gemini fails.

## Regression and credential checks

| Check | Observed |
| --- | --- |
| Full backend pytest | 383 passed, 2 dependency warnings |
| Vitest | 50 passed |
| Playwright | 7 passed |
| Ruff, mypy, frontend lint, TypeScript and production build | Passed. Existing bundle/dependency build warnings remained |
| Credential-shaped patterns in local reports, source fixtures, test and benchmark artifacts | 0 across 3,231 files |
| Credential-shaped patterns in Git refs and reflogs | 0 across 634 blob, commit and tag objects |
| Credential-shaped patterns in retained isolated backend, worker, scheduler and frontend logs | 0 across 218,741 bytes |

The scanner reports only counts for Gemini credential formats. The ignored local environment configuration intentionally contains the active credential and was outside the scan. The isolated stack's email verification was restored after benchmarking.
