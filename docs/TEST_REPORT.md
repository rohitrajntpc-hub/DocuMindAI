# DocuMind AI test report

> Historical QA snapshot at 7d533dc. Current release results are recorded in [the release checklist](RELEASE_CHECKLIST.md).

## Checkout and environment

- Checkout: `D:\DocuMindAI`, branch `main`, starting commit `7d533dc`. `git status --short --branch` was clean before the run.
- Milestone commits exist for M0 `02a193a`, M1 `9e3b96e`, M2 `42895ef`, M3 `18c686a`, M4 `ca3dc6c`, M5 `6f835d6`, M6 `5ec07aa`, M7 `44ab1bf`, M8 `82cfe07`, and M9 `7249302`. This is delivery history. Scope gaps are recorded in `docs/COMPLETION_STATUS.md` and `docs/DEFERRED.md`.
- `docker compose up -d db redis mailhog` exited 0. PostgreSQL and Redis were healthy, and the MailHog API returned HTTP 200. The direct FastAPI health endpoint and the frontend proxy health endpoint returned HTTP 200 with status `ok`.
- `docker compose exec -T backend alembic upgrade head` exited 0. `alembic current` reported `0009_tenant_rls (head)`. The main database was already at head. Backend integration tests created their own PostgreSQL schemas and ran the subsequent migrations there.
- PowerShell launched all commands. The backend suite used the Docker worker with Python 3.12 and real Tesseract, current read-only source mounts, and pytest-cov 6.2.1 supplied from scratch storage. The main running app was used for health probes. Playwright used separate `documindai-sdet` services, volumes and ports.

## Results

| Test suite | Total | Passed | Failed | Skipped | Coverage % |
|---|---:|---:|---:|---:|---:|
| Backend pytest | 37 | 37 | 0 | 0 | 85% (1,797 / 2,124 statements) |
| Security checks (subset of backend) | 9 | 9 | 0 | 0 | Included in backend |
| Processing edge cases (subset of backend) | 8 | 8 | 0 | 0 | Included in backend |
| Additional PDF and storage probes | 4 | 4 | 0 | 0 | Not collected |
| Frontend Vitest | 10 | 10 | 0 | 0 | Not collected |
| Playwright E2E | 1 | 1 | 0 | 0 | Not collected |

Subset rows are included in the backend count. Across the four independent suites, 52 cases passed, with zero failed or skipped. Backend elapsed time was 46.15 s with two dependency warnings. Playwright elapsed time was 21.7 s. Coverage is statement coverage from the requested `--cov=app --cov-report=term-missing` invocation. The prior audit used combined statement and branch coverage, so the percentages measure different things.

| Command/check | Result | Evidence |
|---|---|---|
| `ruff check .` | Pass | All checks passed |
| `mypy app` | Pass | No issues in 50 source files |
| `pytest -x --maxfail=5 --cov=app --cov-report=term-missing` | Pass | Docker worker invoked with additional JUnit output and disabled pytest cache |
| `npm run lint` | Pass | Exit 0 |
| `npm run typecheck` | Fail (configuration) | Exit 1, missing npm script |
| `tsc --noEmit` | Pass | Direct TypeScript fallback, exit 0 |
| `npm run test` | Pass | 3 files and 10 tests |
| `npm run build` | Pass | TypeScript/Vite build, exit 0. Vite warned that the main minified chunk exceeded 500 kB |
| `npx playwright test` | Pass | Chrome against isolated Docker stack |

## Security evidence

- Tenant scope: `test_audit_tenant_boundary_for_documents_invoice_data_audit_and_exports` checks Org A against Org B's documents, invoice-derived extraction/findings, audit, CSV and PDF. It also verifies Org A's own report does not contain Org B's seeded invoice total. A direct invoice detail/list endpoint does not exist.
- RBAC: `test_audit_viewer_cannot_approve_or_delete` denies same-tenant Viewer approval and deletion and confirms owner approval succeeds. `test_cross_tenant_and_role_permissions` verifies membership boundaries and rejects role escalation. `test_rls_filters_docs_for_nonowner` verifies PostgreSQL isolation on documents for a temporary non-owner role.
- JWT and rate limiting: `test_expired_and_invalid_signature_rejected`, `test_refresh_rotation_and_replay_revocation`, and `test_rate_limit_uses_redis` passed. The rate-limit test exercises the dependency with real Redis. It does not drive a public endpoint at sustained load.
- Upload and ticket protection: `test_audit_upload_rejects_renamed_executable_and_bounds_storage` rejects a renamed synthetic MZ fixture, checks magic bytes, constrains path handling, and rejects an oversized file with a reduced test limit. `test_audit_download_ticket_expires` covers a valid and expired ticket. A separate scratch storage probe exercised the configured default 25 MiB cap.

## Processing edge-case evidence

| Scenario | Result | Test or probe |
|---|---|---|
| Corrupted PDF | Pass | `test_corrupted_pdf_is_rejected` |
| Scanned PDF and image OCR routing | Pass | `test_scanned_pdf_and_image_go_through_ocr`, OCR response replaced in this case |
| Real OCR on image | Pass | `test_real_ocr_on_rendered_invoice`, Tesseract in Docker |
| Raster-only scanned PDF, real OCR | Pass | Scratch `test_raster_only_pdf_runs_real_ocr`, verified invoice total |
| Large PDF, 50 vs 51 pages | Pass | Scratch `test_large_pdf_page_boundary[50]` and `[51]`, each with a 5 MiB synthetic embedded stream. Extraction accepted 50 and rejected 51 with `page_limit` |
| File size over default cap | Pass | Scratch `test_storage_rejects_one_byte_over_default_cap`, 25 MiB plus one byte through storage directly |
| Same invoice uploaded twice | Pass | `test_duplicate_file_uploads_persist_an_exact_match` verifies two uploads and one exact-content finding |
| LLM timeout | Pass with stub | `test_provider_timeout_keeps_local_evidence`, simulated timeout |
| Malformed LLM response | Pass with stub | `test_gemini_null_candidate_falls_back_to_local`, mocked HTTP envelope |
| Concurrent workers | Pass | `test_simultaneous_workers_claim_once`, two sessions contend for one job |
| Repeat completion | Pass | `test_job_claim_is_exclusive_and_completion_is_idempotent` |
| Financial regression tests | Pass | Decimal rounding, GSTIN checksum, mismatch flags, invalid line items and source preservation |

The four scratch probes were run outside the repository. They do not add persistent regression tests to the project.

## Failures

| File | Test or command | Error | Probable root cause |
|---|---|---|---|
| `frontend/package.json` | `npm run typecheck` (exit 1) | `Missing script: "typecheck"` | TypeScript runs through the build and direct compiler invocation, but there is no dedicated npm script. |

No test case failed in the backend, scratch probes, Vitest, or Playwright. The npm script failure above is a command configuration failure, not a failed assertion.

## Missing or limited regression coverage

- A direct tenant-scoped invoice list/detail API and dedicated Invoices UI are absent. Current tenant regression coverage uses invoice-derived findings and exports.
- Positive role-specific workflow tests for Finance Manager and Accountant, a complete endpoint-by-role matrix, and production non-owner RLS configuration across tenant tables.
- Rate-limit responses through a real public HTTP route under load, Redis outage/recovery behavior, and multi-instance rate limiting behavior.
- HTTP-level streaming, multipart and proxy request-limit tests at the production threshold. The byte-cap scratch probe covers the storage layer; the large PDF probes cover extraction, not an end-to-end near-limit upload.
- Durable regression tests for the scratch 50/51-page, default byte limit, and raster-only PDF probes; representative throughput, worker loss mid-job, stale lease recovery, and retry exhaustion tests.
- Live Gemini and tenant-consent/redaction end-to-end tests with a real provider. This run only exercised stubbed timeout and malformed payload.
- Real ClamAV scanning, production TLS/SMTP, issued security log redaction, backups/restores and hosted CI execution.
- End-to-end three-way match discrepancies, rejected-to-reprocessed flow, opt-in approval email, and independent browser tests for purchasing, reports and organization settings.

## Change scope

No application code, tests, dependency manifests or migrations were edited for this run. Tool installation and the additional probes lived in scratch storage or ignored build/dependency directories. `docs/TEST_REPORT.md` is the only repository change.
