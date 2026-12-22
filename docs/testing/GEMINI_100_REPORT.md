# Live Gemini benchmark

The requested model was gemini-3.5-flash-lite. The local key was set and the Google API preflight returned HTTP 200. The app used 100 frozen synthetic invoices: 50 digital and 50 scanned. Each group contains 25 GST and 25 other invoices.

[Gemini model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite)

Manifest SHA-256: fa7134ac19a68d5c9c9ebd61170dbcd75b25558febaa8b25b7788802070e88ed.

The first attempt was stopped after Google returned HTTP 400 for the provider's constrained decoder schema and the app fell back to local extraction. The fix uses JSON mode with the schema in the prompt, with strict schema and page-evidence checks in the app.

| Mode | Pipeline state | Observed provider | Documents |
|---|---|---|---|
| digital | complete | gemini | 42 |
| digital | complete | local | 8 |
| scanned | complete | gemini | 43 |
| scanned | complete | local | 7 |

Gemini produced **85/100** completed extractions. The accuracy, hallucination and calibration tables include only completed Gemini records. Headline field accuracy uses the benchmark's header and aggregate line fields.

The first full pass recorded 42/100 Gemini extractions. A single reprocess of 58 fallback records recovered 43. The benchmark preserves the original checkpoints. Some requests returned local fallback, and a separate provider probe observed HTTP 503. The captured probe does not establish the precise cause of every fallback.

| Segment | Gemini documents | Known-present exact accuracy | Known-absent hallucination |
|---|---|---|---|
| All | 85 | 98.1% (856/873; 95% CI 96.9%–98.8%) | 0.0% (0/431; 95% CI 0.0%–0.9%) |
| digital | 42 | 100.0% (432/432; 95% CI 99.1%–100.0%) | 0.0% (0/213; 95% CI 0.0%–1.8%) |
| scanned | 43 | 96.1% (424/441; 95% CI 93.9%–97.6%) | 0.0% (0/218; 95% CI 0.0%–1.7%) |
| gst_invoice | 42 | 97.8% (443/453; 95% CI 96.0%–98.8%) | 0.0% (0/163; 95% CI 0.0%–2.3%) |
| other_invoice | 43 | 98.3% (413/420; 95% CI 96.6%–99.2%) | 0.0% (0/268; 95% CI 0.0%–1.4%) |

Digital minus scanned exact-match accuracy: **+3.9 percentage points**.

| Field | Exact accuracy | Hallucination |
|---|---|---|
| vendor_name | 89.4% (76/85; 95% CI 81.1%–94.3%) | — (n=0) |
| invoice_number | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| invoice_date | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| due_date | 100.0% (66/66; 95% CI 94.5%–100.0%) | 0.0% (0/19; 95% CI 0.0%–16.8%) |
| subtotal | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| tax_amount | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| total | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| currency | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| vendor_gstin | 83.3% (35/42; 95% CI 69.4%–91.7%) | 0.0% (0/43; 95% CI 0.0%–8.2%) |
| line_item_count | 100.0% (85/85; 95% CI 95.7%–100.0%) | — (n=0) |
| line_item_totals | 98.8% (84/85; 95% CI 93.6%–99.8%) | — (n=0) |

## Returned confidence

| Band | Scored fields | Mean confidence | Exact accuracy |
|---|---|---|---|
| Low (≤0.50) | 0 | — | — (n=0) |
| Middle (>0.50 and <0.80) | 0 | — | — (n=0) |
| High (≥0.80) | 703 | 97.0% | 97.7% (687/703; 95% CI 96.3%–98.6%) |

Three-bin expected calibration error: **0.7%** across 703 returned known-present fields.

Missing fields have no confidence and are excluded from calibration. Empty bands cannot be compared. Hallucination measures corroborated application output for annotated absent fields. Field-level Wilson intervals are descriptive because fields within one document can be correlated.

Provider fix: e747d4b. Targeted backend checks passed 51/51 and the complete backend suite passed 359/359 with two dependency warnings. The initial exposed credential was revoked before the replacement was stored. Temporary email-free signup in the isolated stack was restored after benchmarking.
