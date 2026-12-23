# DocuMind AI release checklist

**Private GitHub push: GO.** The code, local verification and tracked-file audit are ready for a private repository. No push was run.

**Production: NO-GO.** Four FATURA invoices now classify and run validation, but their locally extracted metadata still produces blocking findings. Hosted CI, external TLS and authenticated production SMTP are unverified.

## Release blocker recheck

| Item | Outcome | Evidence |
| --- | --- | --- |
| Previously exposed database credential | Resolved locally | The Settings attribute was introduced at `backend/app/settings.py:10` in `d1af145`. It was at line 13 when masking was added in `2d1ef80`. The sanitized incident record is `docs/KNOWN_ISSUES.md:8` at `bd463d9`. The original traceback was transient. Exact matches for both old DB passwords appeared only at `.env:3` and `.env:8` before rotation and did not appear in reachable or reflog history. Both roles now use independent, randomly generated 64-character values in the ignored environment file. Compose requires the variables and has no literal password defaults. |
| Fresh reset and migrations | Pass | The requested default-project `docker compose down -v` removed its PostgreSQL and document volumes. Rebuild and startup passed. Explicit migration-role upgrade succeeded and current reported `0013_provider_fallback (head)`. Direct API health and readiness both returned HTTP 200. |
| G663 false blocking arithmetic finding | Resolved | OCR variants read the quantity as both 1 and 4. The provider reported certainty even though its own source was OCR. Source evidence now limits confidence. The clean replay kept the values intact and classified the mismatch as a human-review warning. High-confidence mismatches remain errors. |
| FATURA classification | Resolved | Real local OCR on the four source images reproduced missing colon delimiters after `Invoice #` and `Invoice number`. Shared ID parsing now recognizes those forms. The serial recheck classified all four as invoices and all reached validation. |
| Unknown documents are reviewable | Backend and browser verified | Unclassified files retain extracted values, run validation, and appear in the Awaiting review queue with a specific finding. Provisional records are excluded from the invoice register, financial totals and reports. |
| Invoice register query | Targeted recheck passed | The browser exposed a SQLAlchemy auto-correlation error in the new provisional-record filter. Two database regressions demonstrated it first and passed after the subquery was aliased in `24fc67b`. |
| Credential and tracked-file audit | Pass | Exact comparisons found zero active credential matches in tracked files or Git history. The pattern scan flagged 12 historical locations and 7 tracked locations containing ordinary test-fixture literals. Ignore-only local candidates were kept separate. No tracked environment file, corpus directory or files at or above 20 MB. The tracked PDF is a generated demo. |
| Git history and publication | Local only | No rewrite was needed for the old database credentials. No GitHub push was run. |

## 100-invoice validation replay

The same 92 authored-clean synthetic controls, four HF fixtures and four FATURA fixtures were used. Validation ran on all 100. Existing field values stayed frozen. Scanned evidence was refreshed where possible, and unrecognized documents were reprocessed locally. A serial retry resolved four FATURA and three HF OCR runs. HF B161 still timed out during refresh and was validated using its frozen extraction. The replay made no live Gemini calls.

Synthetic false-flag rates use the 92 authored-clean documents. The all-source column is the frequency of each finding across all 100 documents. External fixture annotations do not establish that every source field is valid.

| Rule | Synthetic flags | All-source flags | Blocking flags |
| --- | ---: | ---: | ---: |
| currency_format | 0/92 (0.0%) | 4/100 | 0/100 |
| field_missing | 18/92 (19.6%) | 26/100 | 0/100 |
| gstin_checksum | 9/92 (9.8%) | 9/100 | 0/100 |
| invalid_date | 0/92 (0.0%) | 4/100 | 4/100 |
| invalid_money | 2/92 (2.2%) | 10/100 | 0/100 |
| invalid_quantity | 0/92 (0.0%) | 4/100 | 0/100 |
| invoice_number | 0/92 (0.0%) | 4/100 | 4/100 |
| line_mismatch | 1/92 (1.1%) | 1/100 | 0/100 |
| required | 0/92 (0.0%) | 4/100 | 4/100 |
| vendor_unverified | 92/92 (100.0%) | 96/100 | 0/100 |

Zero synthetic controls received a blocking finding. Every rule above 5% of the controls remained advisory. The four FATURA invoices reached validation and received blocking findings for missing or malformed extracted fields. These findings leave representative external-invoice quality below the production gate.

## Latest local verification

| Check | Total | Passed | Failed | Skipped | Evidence |
| --- | ---: | ---: | ---: | ---: | --- |
| pytest --cov=app --cov-branch | 406 | 406 | 0 | 0 | Full suite across three disjoint groups, with 92% combined statement and branch coverage |
| npm run test | 50 | 50 | 0 | 0 | Vitest, six files |
| npx playwright test --workers=1 | 8 | 8 | 0 | 0 | Isolated Chromium run, 1.7 minutes |
| ruff check . | — | — | — | — | Exit 0 on final source |
| mypy app | — | — | — | — | Zero issues in 53 source files on final code |
| npm run lint | — | — | — | — | Exit 0, including after the last browser test adjustment |
| npm run typecheck | — | — | — | — | Exit 0 |
| npm run build | — | — | — | — | Exit 0. The 628.97 kB bundle still emits a size warning. |

The README smoke check used a fresh local clone, independent credentials and port overrides. PostgreSQL and Redis started, migrations reached head, and both health probes returned 200. The final invoice-register correction was applied to the test checkout and verified against the same fresh database. The final application and frontend verification used local services. Hosted GitHub Actions, external TLS and an authenticated production SMTP relay remain unverified.

The first browser setup used the default CORS origin with an alternate port. That run was interrupted after origin errors were observed. The next run found the SQL regression and an incorrect queue locator. Both were corrected. In the subsequent 7/8 run, the signup API returned 202 in 19.7 seconds, and the dashboard assertion expired before sign-in completed. The upload-to-approval and unclassified review workflows passed in that run. A one-worker attempt during concurrent backend coverage was stopped after a timeout. The final isolated one-worker run passed all eight tests, including signup in 2.4 seconds.

The earlier untracked `docs/TEST_REPORT.md` is committed as a historical QA snapshot. The secret scanner wrote redacted locations to the ignored `test_corpus/release-final-secret-locations.txt`. The eight reset-stack logs had zero detected credential patterns.

## Earlier verification and baseline

### Financial validation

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
