# OCR and validation follow-up

## OCR preprocessing on the 29 original misses

The same archived files ran through the current Tesseract worker image with OMP_THREAD_LIMIT=1. A document passes when classification, exact normalized page evidence and known-absent field checks pass. This intentionally selected group measures recovery on failures. It cannot estimate accuracy on a general sample or measure regressions on the original passes.

| Configuration | Documents passed | Matching reported evidence | OCR errors |
| --- | ---: | ---: | ---: |
| Original pipeline | 0/29 | 161/179 | 0 |
| Contrast (1% clipping) | 6/29 | 172/185 | 0 |
| Otsu binarization | 1/29 | 158/175 | 0 |
| 1.5× DPI upscaling | 5/29 | 166/179 | 0 |
| Projection deskew + contrast | 3/29 | 179/196 | 0 |
| Tesseract orientation (OSD) | 0/29 | 161/179 | 0 |
| Masthead OCR + deskew + contrast | 11/29 | 227/244 | 0 |

At least one variant recovered 15/29. This is retrospective per-document selection. The best single configuration recovered 11/29. Fourteen failed every tested variant and remain unresolved under this experiment. OSD returned an angle on 0/31 attempted pages. Evidence denominators vary with recovered fields. OCR production defaults were outside the experiment.

All 29 are machine-printed English/Latin fixtures. The source PDFs contain 144 DPI rasters and the photos carry no physical DPI. Source layout includes tables. A GSTIN string mismatch identifies the immediate symptom. The trial does not isolate the contribution of resolution, font glyphs and contrast for each GSTIN. Generator blur and skew are marked only where the synthetic inputs applied them.

| Fixture | Observed reason and fixture evidence | Deskew estimate | Passing variants |
| --- | --- | ---: | --- |
| B403 | GSTIN glyph transcription at 144 DPI | 0° | contrast, binarized, upscaled, deskew, layout |
| B407 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B410 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B411 | GSTIN glyph transcription at 144 DPI. Generator applied light blur and ~1° tilt | -1° | contrast, upscaled |
| B419 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B422 | GSTIN glyph transcription at 144 DPI | 0° | contrast |
| B431 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B434 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B438 | GSTIN glyph transcription at 144 DPI. Generator applied light blur and ~1° tilt | 1° | contrast, upscaled, deskew, layout |
| B443 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B446 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B447 | GSTIN glyph transcription at 144 DPI. Generator applied light blur and ~1° tilt | -1° | upscaled |
| B455 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B458 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B462 | Whole-page OCR omits the masthead above the table at 144 DPI. Generator applied light blur and ~1° tilt | 1° | layout |
| B463 | Whole-page OCR omits the masthead above the table at 144 DPI | 0° | layout |
| B466 | Whole-page OCR omits the masthead above the table at 144 DPI | 0° | layout |
| B468 | Whole-page OCR omits the masthead above the table at 144 DPI. Generator applied light blur and ~1° tilt | 1° | layout |
| B472 | Whole-page OCR omits the masthead above the table at 144 DPI | 0° | layout |
| B474 | Whole-page OCR omits the masthead above the table at 144 DPI. Generator applied light blur and ~1° tilt | 1° | layout |
| B478 | Whole-page OCR omits the masthead above the table at 144 DPI | 0° | layout |
| B480 | Whole-page OCR omits the masthead above the table at 144 DPI. Generator applied light blur and ~1° tilt | 1° | contrast, layout |
| B482 | GSTIN glyph transcription at 144 DPI | 0° | None |
| B487 | GSTIN glyph transcription at 144 DPI | 0° | contrast, upscaled |
| B491 | GSTIN glyph transcription at 144 DPI | 0° | None |
| photo-1 | 12° injected photo rotation. Degraded first-page heading and metadata | -12° | None |
| photo-2 | GSTIN glyph transcription in photo without DPI metadata | 0° | None |
| photo-3 | 12° injected photo rotation. Degraded first-page heading and metadata | -11° | deskew, layout |
| photo-5 | 12° injected photo rotation. Degraded first-page heading and metadata | -12° | None |

## Negative upload files

Expected reject was zero **within the 37 reported failures**. Four clean upload rejections were already counted among the original passes. The other two reached their expected worker rejection, but the original scorer called them failures. The corrected rubric gives all six credit. A separate API probe captured the literal upload status and verified the two terminal worker codes.

| Fixture | Expected | Original actual | Corrected live retest |
| --- | --- | --- | --- |
| invalid-type | Reject inert text presented as a PDF | HTTP 415 (pass) | HTTP 415 (pass) |
| empty | Reject zero bytes | HTTP 415 (pass) | HTTP 415 (pass) |
| plain | Reject unsupported text type | HTTP 415 (pass) | HTTP 415 (pass) |
| oversize | Reject file beyond 25 MiB | HTTP 413 (pass) | HTTP 413 (pass) |
| corrupt | Reject malformed PDF during parsing | HTTP 201 → failed (invalid_pdf) (scoring error) | HTTP 201 → failed (invalid_pdf) (pass) |
| locked | Reject password-protected PDF during parsing | HTTP 201 → failed (encrypted_pdf) (scoring error) | HTTP 201 → failed (encrypted_pdf) (pass) |

## 40 new fault-injected invoices

All 40 synthetic PDFs were fresh, with unique hashes. The run exercised real PDF text extraction and invoice validation in the worker image, then repeated validation with the authored fields to isolate extractor effects. A detection requires a finding relevant to the injected fault. An unrelated vendor-verification warning receives no credit.

| Fault and fixture IDs | Detected with PDF extraction | Detected with authored fields | Observed behavior |
| --- | ---: | ---: | --- |
| Half-cent rounding (QA2-001–QA2-008) | 0/8 | 0/8 | The invoices explicitly declare half-up at half-cent ties. The current validator uses half-even, so it accepted these eight half-even amounts. |
| Zero quantity (QA2-009–QA2-015) | 3/7 | 3/7 | Three charged zero-quantity lines triggered line arithmetic mismatches. Four zero-quantity/zero-total rows passed. |
| Negative line (QA2-016–QA2-022) | 3/7 | 3/7 | Three negative quantities triggered invalid_quantity. Four internally balanced negative-price lines on standard-sale fixtures passed. |
| Wrong currency symbol (QA2-023–QA2-028) | 0/6 | 0/6 | The amount parser strips the printed currency prefix and the currency field is checked independently. All six conflicting symbols passed. |
| GSTIN state mismatch (QA2-029–QA2-034) | 0/6 | 0/6 | All six GSTINs have valid checksums and a prefix inconsistent with the printed supplier state. Supplier state has no modeled field for this comparison. |
| Duplicate line ID (QA2-035–QA2-040) | 0/6 | 0/6 | Both rows carried the same explicit line ID. Both were extracted and counted. The validator does not check repeated IDs. |

Detection was **6/40 (15.0%)** in both paths. The new set has no clean control group, so it cannot estimate false positives. The 16/16 earlier checks exercised different fault families.

[Live Gemini follow-up](GEMINI_100_REPORT.md)
