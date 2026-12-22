# DocuMindAI baseline benchmark

Frozen manifest SHA-256: `58c1b7a5db7fd45f25160af0a4dec3fa313c5c4b482f4cbcfb50e63430aa01cd`. Requested provider: **local**.
No benchmark-driven app or prompt changes were applied.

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

Mean API-observed elapsed time among completed documents: **10.12 s** (n=300, approximate 95% mean CI 9.95–10.29 s).

## Segmented extraction

Receipt and invoice scores stay separate. Small buckets have wide intervals and should be treated as directional. Fields within one document are correlated, so Wilson intervals over fields can be optimistic.

### gst_invoice

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 138 | 34.0% (506/1490; 95% CI 31.6%–36.4%) | 0.0% (0/535; 95% CI 0.0%–0.7%) | 94.9% (667/703; 95% CI 93.0%–96.3%) | 100.0% (138/138; 95% CI 97.3%–100.0%) |
| source: fatura-replacement | 45 | 33.1% (161/486; 95% CI 29.1%–37.4%) | 0.0% (0/174; 95% CI 0.0%–2.2%) | 94.6% (212/224; 95% CI 90.9%–96.9%) | 100.0% (45/45; 95% CI 92.1%–100.0%) |
| source: katana-replacement | 1 | 0.0% (0/10; 95% CI 0.0%–27.8%) | 0.0% (0/4; 95% CI 0.0%–49.0%) | — (n=0) | 100.0% (1/1; 95% CI 20.7%–100.0%) |
| source: local-fault | 17 | 36.4% (67/184; 95% CI 29.8%–43.6%) | 0.0% (0/67; 95% CI 0.0%–5.4%) | 95.8% (91/95; 95% CI 89.7%–98.4%) | 100.0% (17/17; 95% CI 81.6%–100.0%) |
| source: local-invoice | 75 | 34.3% (278/810; 95% CI 31.1%–37.7%) | 0.0% (0/290; 95% CI 0.0%–1.3%) | 94.8% (364/384; 95% CI 92.1%–96.6%) | 100.0% (75/75; 95% CI 95.1%–100.0%) |
| mode: digital | 47 | 39.8% (202/507; 95% CI 35.7%–44.2%) | 0.0% (0/199; 95% CI 0.0%–1.9%) | 100.0% (256/256; 95% CI 98.5%–100.0%) | 100.0% (47/47; 95% CI 92.4%–100.0%) |
| mode: scanned | 91 | 30.9% (304/983; 95% CI 28.1%–33.9%) | 0.0% (0/336; 95% CI 0.0%–1.1%) | 91.9% (411/447; 95% CI 89.1%–94.1%) | 100.0% (91/91; 95% CI 95.9%–100.0%) |
| pages: 1 | 120 | 34.5% (452/1309; 95% CI 32.0%–37.1%) | 0.0% (0/452; 95% CI 0.0%–0.8%) | 95.2% (598/628; 95% CI 93.3%–96.6%) | 100.0% (120/120; 95% CI 96.9%–100.0%) |
| pages: 2 | 18 | 29.8% (54/181; 95% CI 23.6%–36.9%) | 0.0% (0/83; 95% CI 0.0%–4.4%) | 92.0% (69/75; 95% CI 83.6%–96.3%) | 100.0% (18/18; 95% CI 82.4%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 12.3% (17/138; 95% CI 7.8%–18.8%) | 73.9% (17/23; 95% CI 53.5%–87.5%) | 12.3% (17/138; 95% CI 7.8%–18.8%) | 21.1% | — (n=0) |
| invoice_number | 23.2% (32/138; 95% CI 16.9%–30.9%) | 100.0% (32/32; 95% CI 89.3%–100.0%) | 23.2% (32/138; 95% CI 16.9%–30.9%) | 37.6% | — (n=0) |
| invoice_date | 12.3% (17/138; 95% CI 7.8%–18.8%) | 73.9% (17/23; 95% CI 53.5%–87.5%) | 12.3% (17/138; 95% CI 7.8%–18.8%) | 21.1% | — (n=0) |
| due_date | 12.7% (14/110; 95% CI 7.7%–20.2%) | 100.0% (14/14; 95% CI 78.5%–100.0%) | 12.7% (14/110; 95% CI 7.7%–20.2%) | 22.6% | 100.0% (28/28; 95% CI 87.9%–100.0%) |
| subtotal | 79.7% (110/138; 95% CI 72.2%–85.6%) | 100.0% (110/110; 95% CI 96.6%–100.0%) | 79.7% (110/138; 95% CI 72.2%–85.6%) | 88.7% | — (n=0) |
| tax_amount | 79.7% (110/138; 95% CI 72.2%–85.6%) | 100.0% (110/110; 95% CI 96.6%–100.0%) | 79.7% (110/138; 95% CI 72.2%–85.6%) | 88.7% | — (n=0) |
| total | 47.1% (65/138; 95% CI 39.0%–55.4%) | 100.0% (65/65; 95% CI 94.4%–100.0%) | 47.1% (65/138; 95% CI 39.0%–55.4%) | 64.0% | — (n=0) |
| currency | 55.8% (77/138; 95% CI 47.5%–63.8%) | 100.0% (77/77; 95% CI 95.2%–100.0%) | 55.8% (77/138; 95% CI 47.5%–63.8%) | 71.6% | — (n=0) |
| vendor_gstin | 43.5% (60/138; 95% CI 35.5%–51.8%) | 54.5% (60/110; 95% CI 45.2%–63.5%) | 43.5% (60/138; 95% CI 35.5%–51.8%) | 48.4% | — (n=0) |
| line_item_count | 1.4% (2/138; 95% CI 0.4%–5.1%) | 100.0% (2/2; 95% CI 34.2%–100.0%) | 1.4% (2/138; 95% CI 0.4%–5.1%) | 2.9% | — (n=0) |
| line_item_totals | 1.4% (2/138; 95% CI 0.4%–5.1%) | 100.0% (2/2; 95% CI 34.2%–100.0%) | 1.4% (2/138; 95% CI 0.4%–5.1%) | 2.9% | — (n=0) |

Vendor fuzzy accuracy at threshold 0.90: **12.3% (17/138; 95% CI 7.8%–18.8%)**.

Confidence on scored, returned values

| Confidence bucket | Exact accuracy |
|---|---|
| Low (≤ 0.50) | — (n=0) |
| Middle (> 0.50 and < 0.80) | 91.2% (641/703; 95% CI 88.9%–93.1%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

### other_invoice

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 92 | 61.9% (441/712; 95% CI 58.3%–65.4%) | 0.0% (0/266; 95% CI 0.0%–1.4%) | 100.0% (560/560; 95% CI 99.3%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) |
| source: fatura-replacement | 15 | 93.2% (137/147; 95% CI 87.9%–96.3%) | 0.0% (0/93; 95% CI 0.0%–4.0%) | 100.0% (192/192; 95% CI 98.0%–100.0%) | 100.0% (15/15; 95% CI 79.6%–100.0%) |
| source: katana-validation | 49 | 16.9% (49/290; 95% CI 13.0%–21.6%) | — (n=0) | — (n=0) | 100.0% (49/49; 95% CI 92.7%–100.0%) |
| source: local-fault | 3 | 86.7% (26/30; 95% CI 70.3%–94.7%) | 0.0% (0/18; 95% CI 0.0%–17.6%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 100.0% (3/3; 95% CI 43.9%–100.0%) |
| source: local-invoice | 25 | 93.5% (229/245; 95% CI 89.7%–95.9%) | 0.0% (0/155; 95% CI 0.0%–2.4%) | 100.0% (332/332; 95% CI 98.9%–100.0%) | 100.0% (25/25; 95% CI 86.7%–100.0%) |
| mode: digital | 43 | 92.9% (392/422; 95% CI 90.0%–95.0%) | 0.0% (0/266; 95% CI 0.0%–1.4%) | 100.0% (560/560; 95% CI 99.3%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) |
| mode: scanned | 49 | 16.9% (49/290; 95% CI 13.0%–21.6%) | — (n=0) | — (n=0) | 100.0% (49/49; 95% CI 92.7%–100.0%) |
| pages: 1 | 85 | 59.1% (383/648; 95% CI 55.3%–62.8%) | 0.0% (0/218; 95% CI 0.0%–1.7%) | 100.0% (465/465; 95% CI 99.2%–100.0%) | 100.0% (85/85; 95% CI 95.7%–100.0%) |
| pages: 2 | 7 | 90.6% (58/64; 95% CI 81.0%–95.6%) | 0.0% (0/48; 95% CI 0.0%–7.4%) | 100.0% (95/95; 95% CI 96.1%–100.0%) | 100.0% (7/7; 95% CI 64.6%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 100.0% | — (n=0) |
| invoice_number | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% (92/92; 95% CI 96.0%–100.0%) | 100.0% | — (n=0) |
| invoice_date | 46.7% (43/92; 95% CI 36.9%–56.9%) | 100.0% (43/43; 95% CI 91.8%–100.0%) | 46.7% (43/92; 95% CI 36.9%–56.9%) | 63.7% | — (n=0) |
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
| Middle (> 0.50 and < 0.80) | 100.0% (609/609; 95% CI 99.4%–100.0%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

### receipt

| Segment | Documents | Known-present exact | Hallucination | Evidence support | Completed |
|---|---|---|---|---|---|
| All | 70 | 34.6% (194/560; 95% CI 30.8%–38.7%) | 0.0% (0/560; 95% CI 0.0%–0.7%) | 99.6% (255/256; 95% CI 97.8%–99.9%) | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| source: cord-replacement | 30 | 35.8% (86/240; 95% CI 30.0%–42.1%) | 0.0% (0/240; 95% CI 0.0%–1.6%) | 100.0% (117/117; 95% CI 96.8%–100.0%) | 100.0% (30/30; 95% CI 88.6%–100.0%) |
| source: sroie-replacement | 40 | 33.8% (108/320; 95% CI 28.8%–39.1%) | 0.0% (0/320; 95% CI 0.0%–1.2%) | 99.3% (138/139; 95% CI 96.0%–99.9%) | 100.0% (40/40; 95% CI 91.2%–100.0%) |
| mode: digital | 17 | 0.0% (0/136; 95% CI 0.0%–2.7%) | 0.0% (0/136; 95% CI 0.0%–2.7%) | — (n=0) | 100.0% (17/17; 95% CI 81.6%–100.0%) |
| mode: scanned | 53 | 45.8% (194/424; 95% CI 41.1%–50.5%) | 0.0% (0/424; 95% CI 0.0%–0.9%) | 99.6% (255/256; 95% CI 97.8%–99.9%) | 100.0% (53/53; 95% CI 93.2%–100.0%) |
| pages: 1 | 70 | 34.6% (194/560; 95% CI 30.8%–38.7%) | 0.0% (0/560; 95% CI 0.0%–0.7%) | 99.6% (255/256; 95% CI 97.8%–99.9%) | 100.0% (70/70; 95% CI 94.8%–100.0%) |

| Field | Exact | Precision | Recall | F1 | Correct null |
|---|---|---|---|---|---|
| vendor_name | 25.7% (18/70; 95% CI 16.9%–37.0%) | 100.0% (18/18; 95% CI 82.4%–100.0%) | 25.7% (18/70; 95% CI 16.9%–37.0%) | 40.9% | — (n=0) |
| invoice_number | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| invoice_date | 25.7% (18/70; 95% CI 16.9%–37.0%) | 100.0% (18/18; 95% CI 82.4%–100.0%) | 25.7% (18/70; 95% CI 16.9%–37.0%) | 40.9% | — (n=0) |
| due_date | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| subtotal | 51.4% (36/70; 95% CI 40.0%–62.8%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 51.4% (36/70; 95% CI 40.0%–62.8%) | 67.9% | — (n=0) |
| tax_amount | 51.4% (36/70; 95% CI 40.0%–62.8%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 51.4% (36/70; 95% CI 40.0%–62.8%) | 67.9% | — (n=0) |
| total | 51.4% (36/70; 95% CI 40.0%–62.8%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 51.4% (36/70; 95% CI 40.0%–62.8%) | 67.9% | — (n=0) |
| currency | 51.4% (36/70; 95% CI 40.0%–62.8%) | 100.0% (36/36; 95% CI 90.4%–100.0%) | 51.4% (36/70; 95% CI 40.0%–62.8%) | 67.9% | — (n=0) |
| vendor_gstin | — (n=0) | — (n=0) | — (n=0) | — | 100.0% (70/70; 95% CI 94.8%–100.0%) |
| line_item_count | 10.0% (7/70; 95% CI 4.9%–19.2%) | 38.9% (7/18; 95% CI 20.3%–61.4%) | 10.0% (7/70; 95% CI 4.9%–19.2%) | 15.9% | — (n=0) |
| line_item_totals | 10.0% (7/70; 95% CI 4.9%–19.2%) | 38.9% (7/18; 95% CI 20.3%–61.4%) | 10.0% (7/70; 95% CI 4.9%–19.2%) | 15.9% | — (n=0) |

Vendor fuzzy accuracy at threshold 0.90: **25.7% (18/70; 95% CI 16.9%–37.0%)**.

Confidence on scored, returned values

| Confidence bucket | Exact accuracy |
|---|---|
| Low (≤ 0.50) | — (n=0) |
| Middle (> 0.50 and < 0.80) | 99.6% (255/256; 95% CI 97.8%–99.9%) |
| High (≥ 0.80) | — (n=0) |

High/low calibration is unavailable when either confidence band is empty.

## Interpretation limits

Synthetic layout, currency, and scan mode are partially associated by construction. Modality results do not isolate the effect of scanning.
Only the local provider was observed. Correct nulls do not establish low hallucination risk for Gemini or for unannotated fields.

| Classification of synthetic receipts | Rate |
|---|---|
| invoice | 51.4% (36/70; 95% CI 40.0%–62.8%) |
| other | 10.0% (7/70; 95% CI 4.9%–19.2%) |
| receipt | 38.6% (27/70; 95% CI 28.0%–50.3%) |

## Validation and business duplicates

| Injected fault | End-to-end detection |
|---|---|
| total_mismatch | 50.0% (2/4; 95% CI 15.0%–85.0%) |
| tax_mismatch | 75.0% (3/4; 95% CI 30.1%–95.4%) |
| gstin_checksum | 100.0% (4/4; 95% CI 51.0%–100.0%) |
| due_before_invoice | 25.0% (1/4; 95% CI 4.6%–69.9%) |
| Financial faults overall | 62.5% (10/16; 95% CI 38.6%–81.5%) |

Financial false-positive rate on clean validated invoices: **32.8% (45/137; 95% CI 25.5%–41.1%)**. Validation was observable for 85.1% (137/161; 95% CI 78.8%–89.8%) eligible clean local invoices.

Business-duplicate precision: **100.0% (1/1; 95% CI 20.7%–100.0%)**. Recall: **25.0% (1/4; 95% CI 4.6%–69.9%)**. The API exposes matched invoice record IDs, so this is a document-warning metric.

Suspected silent correction candidates: **0**. Matching the recomputed value is evidence for investigation. It does not establish the cause of the changed value.

| Document | Field | Printed | Extracted |
|---|---|---|---|

## Largest observed failure patterns

### 1. Missing line_item_count (251)

| Document | Expected | Got |
|---|---|---|
| B001 | 8 | null |
| B002 | 15 | null |
| B003 | 7 | null |

### 2. Missing invoice_date (216)

| Document | Expected | Got |
|---|---|---|
| B001 | "2025-01-03" | null |
| B003 | "2025-01-05" | null |
| B005 | "2025-01-07" | null |

### 3. Missing line_item_totals (203)

| Document | Expected | Got |
|---|---|---|
| B001 | ["210.15", "417.33", "212.13", "333.34", "283.77", "293.93", "76.77", "382.88"] | null |
| B002 | ["74.55", "179.19", "73.77", "62.30", "130.77", "13.38", "63.62", "166.72", "241.02", "45.15", "221.06", "100.65", "127.30", "126.56", "96.66"] | null |
| B003 | ["378.18", "61.52", "425.16", "60.39", "174.36", "131.88", "133.77"] | null |

### 4. Missing vendor_name (167)

| Document | Expected | Got |
|---|---|---|
| B001 | "Fictitious Nebula Supply 02" | null |
| B003 | "Fictitious Nebula Supply 04" | null |
| B005 | "Fictitious Nebula Supply 06" | null |

### 5. Missing total (155)

| Document | Expected | Got |
|---|---|---|
| B001 | "2608.15" | null |
| B005 | "1360.49" | null |
| B006 | "2375.68" | null |

### 6. Missing subtotal (110)

| Document | Expected | Got |
|---|---|---|
| B006 | "2013.29" | null |
| B010 | "1442.28" | null |
| B018 | "728.20" | null |

### 7. Missing tax_amount (110)

| Document | Expected | Got |
|---|---|---|
| B006 | "362.39" | null |
| B010 | "259.61" | null |
| B018 | "131.08" | null |

### 8. Missing invoice_number (106)

| Document | Expected | Got |
|---|---|---|
| B001 | "BEN-1137" | null |
| B005 | "BEN-1685" | null |
| B006 | "BEN-1822" | null |

### 9. Missing due_date (96)

| Document | Expected | Got |
|---|---|---|
| B001 | "2025-01-19" | null |
| B003 | "2025-01-23" | null |
| B006 | "2025-01-29" | null |

### 10. Missing currency (95)

| Document | Expected | Got |
|---|---|---|
| B006 | "INR" | null |
| B007 | "INR" | null |
| B010 | "INR" | null |

## Most error-prone fields

| Bucket | Field | Incorrect known-present values |
|---|---|---|
| gst_invoice | line_item_count | 98.6% (136/138; 95% CI 94.9%–99.6%) |
| gst_invoice | line_item_totals | 98.6% (136/138; 95% CI 94.9%–99.6%) |
| gst_invoice | invoice_date | 87.7% (121/138; 95% CI 81.2%–92.2%) |
| gst_invoice | vendor_name | 87.7% (121/138; 95% CI 81.2%–92.2%) |
| gst_invoice | invoice_number | 76.8% (106/138; 95% CI 69.1%–83.1%) |
| gst_invoice | due_date | 87.3% (96/110; 95% CI 79.8%–92.3%) |
| gst_invoice | vendor_gstin | 56.5% (78/138; 95% CI 48.2%–64.5%) |
| gst_invoice | total | 52.9% (73/138; 95% CI 44.6%–61.0%) |
| gst_invoice | currency | 44.2% (61/138; 95% CI 36.2%–52.5%) |
| gst_invoice | subtotal | 20.3% (28/138; 95% CI 14.4%–27.8%) |
| gst_invoice | tax_amount | 20.3% (28/138; 95% CI 14.4%–27.8%) |
| other_invoice | line_item_count | 69.2% (63/91; 95% CI 59.1%–77.8%) |
| other_invoice | invoice_date | 53.3% (49/92; 95% CI 43.1%–63.1%) |
| other_invoice | subtotal | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | tax_amount | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | total | 52.7% (48/91; 95% CI 42.6%–62.7%) |
| other_invoice | line_item_totals | 34.9% (15/43; 95% CI 22.4%–49.8%) |
| other_invoice | currency | 0.0% (0/43; 95% CI 0.0%–8.2%) |
| other_invoice | due_date | 0.0% (0/35; 95% CI 0.0%–9.9%) |
| other_invoice | invoice_number | 0.0% (0/92; 95% CI 0.0%–4.0%) |
| other_invoice | vendor_gstin | — (n=0) |
| other_invoice | vendor_name | 0.0% (0/43; 95% CI 0.0%–8.2%) |
| receipt | line_item_count | 90.0% (63/70; 95% CI 80.8%–95.1%) |
| receipt | line_item_totals | 90.0% (63/70; 95% CI 80.8%–95.1%) |
| receipt | invoice_date | 74.3% (52/70; 95% CI 63.0%–83.1%) |
| receipt | vendor_name | 74.3% (52/70; 95% CI 63.0%–83.1%) |
| receipt | currency | 48.6% (34/70; 95% CI 37.2%–60.0%) |
| receipt | subtotal | 48.6% (34/70; 95% CI 37.2%–60.0%) |
| receipt | tax_amount | 48.6% (34/70; 95% CI 37.2%–60.0%) |
| receipt | total | 48.6% (34/70; 95% CI 37.2%–60.0%) |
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
