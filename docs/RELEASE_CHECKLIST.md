# DocuMind AI pre-release checklist

**Verdict: NO-GO for production release.** A verified clean scan produces a blocking arithmetic finding. Four labeled FATURA invoices bypassed invoice validation because the classifier selected the other-document path. Rotation of the previously exposed local database password remains open.

## Financial validation

The 100-document replay used the same fixed extraction checkpoints before and after. It included 92 authored-clean synthetic invoices, four HuggingFace Katana invoices and four FATURA invoices. The classifier selected 96 for invoice validation. The requested sample_data directory was absent. The generated demo is separately stored under samples.

Synthetic false-flag rates use the 92 authored-clean controls. The two 96-document columns count rule occurrences, including the four HF invoices with partial annotations. Vendor verification and missing inputs are advisories.

| Rule | Synthetic false rate before | All flags before | All flags after | Blocking after |
| --- | ---: | ---: | ---: | ---: |
| currency_format | 0/92 (0.0%) | 4/96 | 4/96 | 0/96 |
| field_missing | Advisory | 22/96 | 22/96 | 0/96 |
| gstin_checksum | 9/92 (9.8%) | 9/96 | 9/96 | 0/96 |
| invalid_money | 2/92 (2.2%) | 6/96 | 6/96 | 0/96 |
| invalid_quantity | 0/92 (0.0%) | 4/96 | 4/96 | 0/96 |
| line_mismatch | 1/92 (1.1%) | 1/96 | 1/96 | 1/96 |
| vendor_unverified | Advisory | 96/96 | 96/96 | 0/96 |

G663 retained a blocking line-arithmetic finding. OCR repeated the unit price in the extended total position. [Known limitations](KNOWN_LIMITATIONS.md)

| New fault | Before | After |
| --- | ---: | ---: |
| Incorrect tax for a declared invoice GST rate | 0/5 | 5/5 |
| Repeated printed line ID | 5/5 | 5/5 |
| English rupee words versus figures | 0/5 | 5/5 |
| Printed supplier state code versus GSTIN | 5/5 | 5/5 |
| Half-cent rounding mismatch | 5/5 | 5/5 |
| **Total** | **15/25** | **25/25** |

The fault PDFs were frozen before the changes. The validator preserved the serialized field values and evidence. The GST check reconciles the declared rate. Legal HSN slab determination remains outside this check.

## Release gates

| Item | Status | Evidence |
| --- | --- | --- |
| Clean validation | NO-GO | One false blocking line flag and four missed FATURA classifications. |
| Prior credential exposure | NO-GO | Historical local database password rotation remains open. No active local credentials matched reachable or reflog Git objects in the final exact-match comparison. |
| Independent financial faults | GO | 25/25 detected, with source field values preserved. |
| OCR selection | GO for scoped regression | 13/29 → 15/29, including both prior selection misses. [Remaining cases](KNOWN_LIMITATIONS.md) |
| Gemini queue, retry and dashboard | Local validation | Redis provider leases, bounded backoff and safe job fallback reasons. Fresh release tests use no Gemini credential. |
| Dependency audit | GO for high/critical threshold | pip-audit 113 → 1 moderate. npm audit 12 → 9 moderate, zero high/critical. [Residual findings](KNOWN_ISSUES.md) |
| Tracked inventory and placeholders | GO | Zero tracked files over 20 MB. Largest 167,796 bytes. The tracked PDF is a generated demo. Credential fields in .env.example are blank. |
| License, disclaimer and ignore rules | GO | MIT, accounting-audit disclaimer and ignore rules for environment files, keys, logs, uploads, coverage and corpus data. |
| Fresh checkout and migrations | GO locally | A disposable clone started with a new PostgreSQL volume. The frontend health proxy and direct API /health and /ready endpoints all returned HTTP 200. The migration role reported `0013_provider_fallback (head)`. The first isolated build attempt stopped on a PyPI timeout. The subsequent build succeeded. |
| Production configuration | GO for local checks | Production Compose rendered with explicit HTTPS origin and SMTP host. Debug disabled, startup rejects unsafe settings, browser headers present, and secure cookies and redacted error responses covered. Live TLS and external SMTP remain unverified. |
| Credential patterns | GO for scanned artifacts | 717 Git objects, 12 history locations containing synthetic fixture literals, and zero gated history matches. The local scan listed ignored local credentials and fixtures. No pattern matches in the disposable stack logs. |
| GitHub CI | Local verification only | Separate backend/frontend verify, Playwright and history-scan jobs. Hosted Actions remain unrun. |
| GitHub publication | Local only | GitHub push was never run. |

## Final local run

| Command | Total | Passed | Failed | Skipped | Coverage / result |
| --- | ---: | ---: | ---: | ---: | --- |
| pytest --cov=app --cov-branch | 400 | 400 | 0 | 0 | 92% combined statements and branches, 713.53 seconds |
| Expanded security selection | 119 | 119 | 0 | 0 | Subset of backend suite, 445.08 seconds [Security test report](SECURITY_TEST_REPORT.md) |
| npm run test | 50 | 50 | 0 | 0 | Vitest, six files |
| npx playwright test | 7 | 7 | 0 | 0 | Chromium, disposable stack |
| ruff check . | — | — | — | — | All checks passed |
| mypy app | — | — | — | — | Zero issues across 53 files |
| npm run lint | — | — | — | — | Exit 0 |
| npm run typecheck | — | — | — | — | Exit 0 |
| npm run build | — | — | — | — | Exit 0, 628.88 kB warning remains |
| pip-audit | — | — | — | — | Audit completed, one moderate finding |
| npm audit | — | — | — | — | Audit completed, nine moderate findings |

Playwright verified the fallback reason in the authenticated dashboard after a real local signup, upload, review and approval. A separate Redis smoke test acquired both configured Gemini slots, rejected a third acquisition while at capacity and reused the slots after release. Live Gemini, hosted Actions, external TLS and production SMTP were unrun in this release verification.
