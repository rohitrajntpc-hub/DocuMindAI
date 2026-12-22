# Benchmark method

Run from the project root in PowerShell with the local Compose services running. The scripts need requests, Pillow, and ReportLab. The generator uses Arial, Times New Roman and Courier New on Windows, or DejaVu fonts on Linux.

```powershell
python scripts/benchmark/prepare.py
python scripts/benchmark/run.py --provider local --workers 8
python scripts/benchmark/score.py
```

Preparation downloads eligible annotated fixtures and fills shortfalls with generated samples. The manifest stores document SHA-256 hashes, reference values, and independent page text where available. Freeze it before any extraction call. A run creates a dedicated organization and records upload IDs and terminal states atomically. Resume with the same provider, manifest and output directory. Use a separate output directory for an after run. Keep the ignored local account file private.

An authorized deployment with a configured worker key and model can be measured using `--provider gemini`. The provider returned by the extraction API determines what actually ran. An image of unknown physical provenance is grouped with scans.

- Text uses Unicode NFKC, case folding, tokenized punctuation and collapsed whitespace. Identifiers and evidence remove separators. Amounts compare as Decimal values with valid thousands separators removed. Dates compare in ISO form. Ambiguous date parsing is month-first for Katana and day-first for INR inputs.
- Fuzzy vendor matching uses SequenceMatcher on normalized text at 0.90. Exact and fuzzy scores are separate. Line totals require an ordered list match in the headline field metric. Positional line observations are also available in CSV.
- Known-present exact accuracy and recall use the known-present field count. Precision uses returned predictions for annotated fields. A wrong prediction contributes a false positive as well as an unrecovered expected value. F1 is a derived metric. Missing annotation keys are unknown and excluded. Explicit nulls are counted separately. Hallucination is a non-null prediction on a known-absent field. Incomplete pipelines get no correct-null credit.
- Evidence needs a normalized snippet on the stated page of independent reference text. The analysis excludes sources without such text. Calibration buckets are low up to 0.50, high from 0.80, and middle otherwise.
- Validation credits the specified finding code. The false-positive rate uses predefined financial flags on clean generated invoices with observable validation. Duplicate precision and recall count documents with warnings. The four positive cases re-render earlier business content. Matched record IDs are insufficient for pair attribution from the public API alone.
- If a returned value equals the arithmetic correction while the expected fault flag is absent, the report records a suspected silent correction. The benchmark cannot identify the stage responsible.
- Wilson 95% intervals apply to proportions. F1 is derived, and mean elapsed time has an approximate interval. Field observations share documents, so field-level Wilson intervals can be optimistic. Small groups are directional. Source, invoice currency and scan mode are partially confounded in this corpus.
