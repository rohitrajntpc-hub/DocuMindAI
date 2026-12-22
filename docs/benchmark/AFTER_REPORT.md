# DocuMindAI after benchmark

Frozen manifest SHA-256: `58c1b7a5db7fd45f25160af0a4dec3fa313c5c4b482f4cbcfb50e63430aa01cd`. Requested provider: **local**.
The same frozen inputs were evaluated after independent regression fixes. OCR ran with one OpenMP thread per process.

## Pipeline reliability

| Outcome | Rate |
|---|---|
| complete | 100.0% (300/300; 95% CI 98.7%–100.0%) |
| pipeline_failed | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| timeout | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| api_error | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| not_run | 0.0% (0/300; 95% CI 0.0%–1.3%) |
| Manual review queue (needs_review) | 100.0% (300/300; 95% CI 98.7%–100.0%) |
| Observed provider: local | 100.0% (300/300; 95% CI 98.7%–100.0%) |

Mean API-observed elapsed time among completed documents: **10.68 s** (n=300, approximate 95% mean CI 10.39–10.98 s).

## Segmented extraction

Receipt and invoice scores stay separate. Small buckets have wide intervals and should be treated as directional. Fields within one document are correlated, so Wilson intervals over fields can be optimistic.

### gst_invoice

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 138 | 79.3% (1181/1490; 95% CI 77.1%–81.2%) | 0.0% (0/535; 95% CI 0.0%–0.7%) | 97.4% (1369/1406; 95% CI 96.4%–98.1%) | 100.0% (138/138; 95% CI 97.3%–100.0%) |
| source: fatura-replacement | 45 | 79.0% (384/486; 95% CI 75.2%–82.4%) | 0.0% (0/174; 95% CI 0.0%–2.2%) | 97.4% (443/455; 95% CI 95.4%–98.5%) | 100.0% (45/45; 95% CI 92.1%–100.0%) |
| source: katana-replacement | 1 | 80.0% (8/10; 95% CI 49.0%–94.3%) | 0.0% (0/4; 95% CI 0.0%–49.0%) | 100.0% (10/10; 95% CI 72.2%–100.0%) | 100.0% (1/1; 95% CI 20.7%–100.0%) |
| source: local-fault | 17 | 81.0% (149/184; 95% CI 74.7%–86.0%) | 0.0% (0/67; 95% CI 0.0%–5.4%) | 97.3% (177/182; 95% CI 93.7%–98.8%) | 100.0% (17/17; 95% CI 81.6%–100.0%) |
| source: local-invoice | 75 | 79.0% (640/810; 95% CI 76.1%–81.7%) | 0.0% (0/290; 95% CI 0.0%–1.3%) | 97.4% (739/759; 95% CI 96.0%–98.3%) | 100.0% (75/75; 95% CI 95.1%–100.0%) |
| mode: digital | 47 | 82.2% (417/507; 95% CI 78.7%–85.3%) | 0.0% (0/199; 95% CI 0.0%–1.9%) | 100.0% (471/471; 95% CI 99.2%–100.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) |
| mode: scanned | 91 | 77.7% (764/983; 95% CI 75.0%–80.2%) | 0.0% (0/336; 95% CI 0.0%–1.1%) | 96.0% (898/935; 95% CI 94.6%–97.1%) | 100.0% (91/91; 95% CI 95.9%–100.0%) |
| pages: 1 | 120 | 79.6% (1042/1309; 95% CI 77.3%–81.7%) | 0.0% (0/452; 95% CI 0.0%–0.8%) | 97.5% (1206/1237; 95% CI 96.5%–98.2%) | 100.0% (120/120; 95% CI 96.9%–100.0%) |
| pages: 2 | 18 | 76.8% (139/181; 95% CI 70.1%–82.3%) | 0.0% (0/83; 95% CI 0.0%–4.4%) | 96.4% (163/169; 95% CI 92.5%–98.4%) | 100.0% (18/18; 95% CI 82.4%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| invoice_number | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| invoice_date | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| due_date | 100.0% (110/110; 95% CI 96.6%–100.0%) | 100.0% (110/110; 95% CI 96.6%–100.0%) | 100.0% (110/110; 95% CI 96.6%–100.0%) | 100.0% | 100.0% (28/28; 95% CI 87.9%–100.0%) |
| subtotal | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| tax_amount | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| total | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| currency | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% (138/138; 95% CI 97.3%–100.0%) | 100.0% | — (n=0) |
| vendor_gstin | 73.2% (101/138; 95% CI 65.2%–79.9%) | 73.2% (101/138; 95% CI 65.2%–79.9%) | 73.2% (101/138; 95% CI 65.2%–79.9%) | 73.2% | — (n=0) |
| line_item_count | 1.4% (2/138; 95% CI 0.4%–5.1%) | 100.0% (2/2; 95% CI 34.2%–100.0%) | 1.4% (2/138; 95% CI 0.4%–5.1%) | 2.9% | — (n=0) |
| line_item_totals | 1.4% (2/138; 95% CI 0.4%–5.1%) | 100.0% (2/2; 95% CI 34.2%–100.0%) | 1.4% (2/138; 95% CI 0.4%–5.1%) | 2.9% | — (n=0) |

Vendor fuzzy accuracy at threshold 0.90: **100.0% (138/138; 95% CI 97.3%–100.0%)**.

Confidence on scored, returned values

| Confidence bucket | Exact accuracy |
|---|---|
| Low (≤ 0.50) | — (n=0) |
| Middle (> 0.50 and < 0.80) | 97.4% (1369/1406; 95% CI 96.4%–98.1%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

### other_invoice

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 92 | 68.8% (490/712; 95% CI 65.3%–72.1%) | 0.0% (0/266; 95% CI 0.0%–1.4%) | 100.0% (560/560; 95% CI 99.3%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) |
| source: fatura-replacement | 15 | 93.2% (137/147; 95% CI 87.9%–96.3%) | 0.0% (0/93; 95% CI 0.0%–4.0%) | 100.0% (192/192; 95% CI 98.0%–100.0%) | 100.0% (15/15; 95% CI 79.6%–100.0%) |
| source: katana-validation | 49 | 33.8% (98/290; 95% CI 28.6%–39.4%) | — (n=0) | — (n=0) | 100.0% (49/49; 95% CI 92.7%–100.0%) |
| source: local-fault | 3 | 86.7% (26/30; 95% CI 70.3%–94.7%) | 0.0% (0/18; 95% CI 0.0%–17.6%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 100.0% (3/3; 95% CI 43.9%–100.0%) |
| source: local-invoice | 25 | 93.5% (229/245; 95% CI 89.7%–95.9%) | 0.0% (0/155; 95% CI 0.0%–2.4%) | 100.0% (332/332; 95% CI 98.9%–100.0%) | 100.0% (25/25; 95% CI 86.7%–100.0%) |
| mode: digital | 43 | 92.9% (392/422; 95% CI 90.0%–95.0%) | 0.0% (0/266; 95% CI 0.0%–1.4%) | 100.0% (560/560; 95% CI 99.3%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) |
| mode: scanned | 49 | 33.8% (98/290; 95% CI 28.6%–39.4%) | — (n=0) | — (n=0) | 100.0% (49/49; 95% CI 92.7%–100.0%) |
| pages: 1 | 85 | 66.7% (432/648; 95% CI 62.9%–70.2%) | 0.0% (0/218; 95% CI 0.0%–1.7%) | 100.0% (465/465; 95% CI 99.2%–100.0%) | 100.0% (85/85; 95% CI 95.7%–100.0%) |
| pages: 2 | 7 | 90.6% (58/64; 95% CI 81.0%–95.6%) | 0.0% (0/48; 95% CI 0.0%–7.4%) | 100.0% (95/95; 95% CI 96.1%–100.0%) | 100.0% (7/7; 95% CI 64.6%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% | — (n=0) |
| invoice_number | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% | — (n=0) |
| invoice_date | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% | — (n=0) |
| due_date | 100.0% (35/35; 95% CI 90.1%–100.0%) | 100.0% (35/35; 95% CI 90.1%–100.0%) | 100.0% (35/35; 95% CI 90.1%–100.0%) | 100.0% | 100.0% (8/8; 95% CI 67.6%–100.0%) |
| subtotal | 47.3% (43/91; 95% CI 37.3%–57.4%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 47.3% (43/91; 95% CI 37.3%–57.4%) | 64.2% | — (n=0) |
| tax_amount | 47.3% (43/91; 95% CI 37.3%–57.4%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 47.3% (43/91; 95% CI 37.3%–57.4%) | 64.2% | — (n=0) |
| total | 47.3% (43/91; 95% CI 37.3%–57.4%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 47.3% (43/91; 95% CI 37.3%–57.4%) | 64.2% | — (n=0) |
| currency | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% | — (n=0) |
| vendor_gstin | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (43/43; 95% CI 91.8%–100.0%) |
| line_item_count | 30.8% (28/91; 95% CI 22.2%–40.9%) | 100.0% (28/28; 95% CI 87.9%–100.0%) | 30.8% (28/91; 95% CI 22.2%–40.9%) | 47.1% | — (n=0) |
| line_item_totals | 65.1% (28/43; 95% CI 50.2%–77.6%) | 100.0% (28/28; 95% CI 87.9%–100.0%) | 65.1% (28/43; 95% CI 50.2%–77.6%) | 78.9% | — (n=0) |

Vendor fuzzy accuracy at threshold 0.90: **100.0% (43/43; 95% CI 91.8%–100.0%)**.

Confidence on scored, returned values

| Confidence bucket | Exact accuracy |
|---|---|
| Low (≤ 0.50) | — (n=0) |
| Middle (> 0.50 and < 0.80) | 100.0% (658/658; 95% CI 99.4%–100.0%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

### receipt

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 70 | 50.7% (284/560; 95% CI 46.6%–54.8%) | 0.0% (0/560; 95% CI 0.0%–0.7%) | 99.7% (323/324; 95% CI 98.3%–99.9%) | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| source: cord-replacement | 30 | 48.3% (116/240; 95% CI 42.1%–54.6%) | 0.0% (0/240; 95% CI 0.0%–1.6%) | 100.0% (135/135; 95% CI 97.2%–100.0%) | 100.0% (30/30; 95% CI 88.6%–100.0%) |
| source: sroie-replacement | 40 | 52.5% (168/320; 95% CI 47.0%–57.9%) | 0.0% (0/320; 95% CI 0.0%–1.2%) | 99.5% (188/189; 95% CI 97.1%–99.9%) | 100.0% (40/40; 95% CI 91.2%–100.0%) |
| mode: digital | 17 | 75.0% (102/136; 95% CI 67.1%–81.5%) | 0.0% (0/136; 95% CI 0.0%–2.7%) | 100.0% (102/102; 95% CI 96.4%–100.0%) | 100.0% (17/17; 95% CI 81.6%–100.0%) |
| mode: scanned | 53 | 42.9% (182/424; 95% CI 38.3%–47.7%) | 0.0% (0/424; 95% CI 0.0%–0.9%) | 99.5% (221/222; 95% CI 97.5%–99.9%) | 100.0% (53/53; 95% CI 93.2%–100.0%) |
| pages: 1 | 70 | 50.7% (284/560; 95% CI 46.6%–54.8%) | 0.0% (0/560; 95% CI 0.0%–0.7%) | 99.7% (323/324; 95% CI 98.3%–99.9%) | 100.0% (70/70; 95% CI 94.8%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| invoice_number | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| invoice_date | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| due_date | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| subtotal | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| tax_amount | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| total | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| currency | 67.1% (47/70; 95% CI 55.5%–77.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) | 67.1% (47/70; 95% CI 55.5%–77.0%) | 80.3% | — (n=0) |
| vendor_gstin | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| line_item_count | 1.4% (1/70; 95% CI 0.3%–7.7%) | 11.1% (1/9; 95% CI 2.0%–43.5%) | 1.4% (1/70; 95% CI 0.3%–7.7%) | 2.5% | — (n=0) |
| line_item_totals | 1.4% (1/70; 95% CI 0.3%–7.7%) | 11.1% (1/9; 95% CI 2.0%–43.5%) | 1.4% (1/70; 95% CI 0.3%–7.7%) | 2.5% | — (n=0) |

Vendor fuzzy accuracy at threshold 0.90: **67.1% (47/70; 95% CI 55.5%–77.0%)**.

Confidence on scored, returned values

| Confidence bucket | Exact accuracy |
|---|---|
| Low (≤ 0.50) | — (n=0) |
| Middle (> 0.50 and < 0.80) | 99.7% (323/324; 95% CI 98.3%–99.9%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

## Interpretation limits

Synthetic layout, currency, and scan mode are partially associated by construction. Modality results do not isolate the effect of scanning.
Only the local provider was observed. Correct nulls do not establish low hallucination risk for Gemini or for unannotated fields.

| Classification of synthetic receipts | Rate |
|---|---|
| other | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | 67.1% (47/70; 95% CI 55.5%–77.0%) |

## Validation and business duplicates

| Injected fault | End-to-end detection |
|---|---|
| total_mismatch | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| tax_mismatch | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| gstin_checksum | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| due_before_invoice | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| Financial faults overall | 100.0% (16/16; 95% CI 80.6%–100.0%) |

Financial false-positive rate on clean validated invoices: **19.9% (32/161; 95% CI 14.4%–26.7%)**. Validation was observable for 100.0% (161/161; 95% CI 97.7%–100.0%) eligible clean local invoices.

Business-duplicate precision: **100.0% (4/4; 95% CI 51.0%–100.0%)**. Recall: **100.0% (4/4; 95% CI 51.0%–100.0%)**. The API exposes matched invoice record IDs, so this is a document-warning metric.

Suspected silent correction candidates: **0**. Matching the recomputed value is evidence for investigation. It does not establish the cause of the changed value.

| Document | Field | Printed | Extracted |
|---|---|---|---|

## Largest observed failure patterns

### 1. Missing line_item_count (260)

| Document | Expected | Got |
|---|---|---|
| B001 | 8 | null |
| B002 | 15 | null |
| B003 | 7 | null |

### 2. Missing line_item_totals (212)

| Document | Expected | Got |
|---|---|---|
| B001 | ["210.15", "417.33", "212.13", "333.34", "283.77", "293.93", "76.77", "382.88"] | null |
| B002 | ["74.55", "179.19", "73.77", "62.30", "130.77", "13.38", "63.62", "166.72", "241.02", "45.15", "221.06", "100.65", "127.30", "126.56", "96.66"] | null |
| B003 | ["378.18", "61.52", "425.16", "60.39", "174.36", "131.88", "133.77"] | null |

### 3. Missing subtotal (71)

| Document | Expected | Got |
|---|---|---|
| B161 | "$ 194,76" | null |
| B162 | "$ 196,97" | null |
| B163 | "$ 15 300,00" | null |

### 4. Missing tax_amount (71)

| Document | Expected | Got |
|---|---|---|
| B161 | "$ 19,48" | null |
| B162 | "$19,70" | null |
| B163 | "$1530,00" | null |

### 5. Missing total (71)

| Document | Expected | Got |
|---|---|---|
| B161 | "$ 214,24" | null |
| B162 | "$ 216,67" | null |
| B163 | "$ 16 830,00" | null |

### 6. Wrong vendor_gstin (37)

| Document | Expected | Got |
|---|---|---|
| B002 | "27ZZZAZ0003Z1Z2" | "272Z2ZAZ00032122" |
| B003 | "27ZZZAZ0004Z1Z1" | "27ZZZAZ00042Z1Z1" |
| B011 | "27ZZZAZ0012Z1Z1" | "27222ZAZ00122121" |

### 7. Missing currency (23)

| Document | Expected | Got |
|---|---|---|
| B211 | "MYR" | null |
| B219 | "MYR" | null |
| B222 | "MYR" | null |

### 8. Missing invoice_date (23)

| Document | Expected | Got |
|---|---|---|
| B211 | "2025-08-01" | null |
| B219 | "2025-08-09" | null |
| B222 | "2025-08-12" | null |

### 9. Missing vendor_name (23)

| Document | Expected | Got |
|---|---|---|
| B211 | "Fictitious Nebula Supply 27" | null |
| B219 | "Fictitious Nebula Supply 35" | null |
| B222 | "Fictitious Nebula Supply 01" | null |

### 10. Wrong line_item_count (8)

| Document | Expected | Got |
|---|---|---|
| B214 | 14 | 3 |
| B216 | 13 | 10 |
| B220 | 11 | 3 |

## Most error-prone fields

| Bucket | Field | Incorrect known-present values |
|---|---|---|
| gst_invoice | line_item_count | 98.6% (136/138; 95% CI 94.9%–99.6%) |
| gst_invoice | line_item_totals | 98.6% (136/138; 95% CI 94.9%–99.6%) |
| gst_invoice | vendor_gstin | 26.8% (37/138; 95% CI 20.1%–34.8%) |
| gst_invoice | currency | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | due_date | 0.0% (0/110; 95% CI 0.0%–3.4%) |
| gst_invoice | invoice_date | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | invoice_number | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | subtotal | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | tax_amount | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | total | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| gst_invoice | vendor_name | 0.0% (0/138; 95% CI 0.0%–2.7%) |
| other_invoice | line_item_count | 69.2% (63/91; 95% CI 59.1%–77.8%) |
| other_invoice | subtotal | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | tax_amount | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | total | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | line_item_totals | 34.9% (15/43; 95% CI 22.4%–49.8%) |
| other_invoice | currency | 0.0% (0/43; 95% CI 0.0%–8.2%) |
| other_invoice | due_date | 0.0% (0/35; 95% CI 0.0%–9.9%) |
| other_invoice | invoice_date | 0.0% (0/92; 95% CI 0.0%–4.0%) |
| other_invoice | invoice_number | 0.0% (0/92; 95% CI 0.0%–4.0%) |
| other_invoice | vendor_gstin | — (n=0) |
| other_invoice | vendor_name | 0.0% (0/43; 95% CI 0.0%–8.2%) |
| receipt | line_item_count | 98.6% (69/70; 95% CI 92.3%–99.7%) |
| receipt | line_item_totals | 98.6% (69/70; 95% CI 92.3%–99.7%) |
| receipt | currency | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | invoice_date | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | subtotal | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | tax_amount | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | total | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | vendor_name | 32.9% (23/70; 95% CI 23.0%–44.5%) |
| receipt | due_date | — (n=0) |
| receipt | invoice_number | — (n=0) |
| receipt | vendor_gstin | — (n=0) |

## Improvement ideas, ordered by likely impact

1. Design receipt-specific extraction and validation while preserving manual review for uncertain classifications.
2. Recover line items from coordinates so separated table columns remain associated.
3. Expand labeled field recognition for invoice numbers, vendors, due dates, and totals.
4. Introduce layout-aware OCR for rotated and multi-column scans.
5. Route unsupported layouts to an explicitly identified provider with a reported fallback.
6. Calibrate model confidence against held-out labeled fields and distinguish unavailable confidence.
7. Verify evidence against the claimed page and retain a reference snippet per value.
8. Gate validation on trustworthy source values and preserve the displayed money fields for review.
9. Track duplicate pair attribution and compare results against clean cross-vendor lookalikes.
10. Validate these ideas on an independent holdout and run a separately identified after benchmark.
