# Benchmark datasets

Only generated invoices and receipts are eligible. Official samples are evaluated as distributed; unlabeled fields remain unknown. Generated replacements are identified separately in the manifest.

| Source | License and provenance | Planned | Handling |
|---|---|---:|---|
| Local synthetic invoices | Original generated data | 100 | Seeded layouts, rendered before any extraction request. |
| FATURA v2 | CC BY 4.0, as documented by the dataset mirror. The authors describe generated invoice images and original text annotations. [Zenodo](https://zenodo.org/records/10371464), [license metadata](https://huggingface.co/datasets/mathieu1256/FATURA2-invoices/commit/80b161015f8639af560ca19273b4fcce1832f3dc) | 60 | Use publisher annotations, or generate replacement invoices if the archive or semantic labels cannot be retrieved. |
| Katana ML/Sparrow invoices | MIT for the annotated HF derivative. Underlying auto-generated invoices are CC BY 4.0. [Hugging Face card](https://huggingface.co/datasets/katanaml-org/invoices-donut-data-v1), [Mendeley source](https://data.mendeley.com/datasets/tnj49gpmtz/2) | 50 | Eligible when annotated rows can be retrieved. |
| mychen76 OCR invoices and receipts | No explicit license found on the published card. [Dataset card](https://huggingface.co/datasets/mychen76/invoices-and-receipts_ocr_v1) | 0 additional | Excluded. |
| ICDAR 2019 SROIE | CC BY 4.0. The publication describes real scanned receipts. [Competition](https://rrc.cvc.uab.es/?ch=13), [dataset card](https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE) | 40 | Excluded under the no-real-business-document rule. Replaced with 40 synthetic narrow receipts. |
| CORD v2 | CC BY 4.0. Images are receipts from real Indonesian stores. [Dataset card](https://huggingface.co/datasets/naver-clova-ix/cord-v2), [author repository](https://github.com/clovaai/cord) | 30 | Excluded under the no-real-business-document rule. Replaced with 30 synthetic tabular receipts. |
| Local injected faults | Original generated data | 20 | Four each for total mismatch, GST tax mismatch, GSTIN checksum, due date, and business duplicate. |

## Baseline allocation

| Source | Used | Reason or handling |
|---|---:|---|
| Local synthetic invoices | 100 | Twelve seeded layouts. |
| FATURA v2 | 0 | Publisher metadata confirmed CC BY 4.0. The first archive probe timed out. The scripted retry provided a partial archive without ingestible original semantic annotations. Added 60 generated invoices. |
| Katana validation images | 49 | Retrieved 49 eligible annotated images. One generated invoice filled the shortfall. The combined seller/address annotation was excluded from vendor scoring. No independent page transcript was supplied. |
| SROIE | 0 | Actual business receipts were excluded. Added 40 synthetic narrow receipts. |
| CORD | 0 | Actual business receipts were excluded. Added 30 synthetic tabular receipts. |
| Injected faults | 20 | Four examples of each fault type. |
| Total | 300 | 251 generated and 49 external generated samples with annotations. |
