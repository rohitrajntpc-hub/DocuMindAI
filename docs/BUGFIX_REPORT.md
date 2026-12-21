# DocuMindAI bugfix report

This pass started at `7d533dc` on `main`. Eight defects reproduced before the fixes. Backend tests used Python 3.12, PostgreSQL, Redis and Tesseract in Docker. Frontend component tests ran under Vitest on Windows. Playwright ran in Chrome against a separate Compose project.

| Bug | Severity | Root cause | Fix | Test added or expanded |
|---|---|---|---|---|
| SMTP relay refusal exposed recipient information in exceptions and stopped notification processing | Medium | The worker let `SMTPRecipientsRefused` propagate and always selected the oldest unsent row. | Log a generic warning, keep refused rows pending and attempt the next eligible row in the batch. `27d4d33` | `backend/tests/test_notifications.py::test_refused_recipient_is_redacted_and_does_not_block_next_notification`. Red on the unhandled SMTP exception. |
| PostgreSQL password appeared in Settings diagnostics | High | The password was a plain string field. | Use `SecretStr` and unwrap only when creating the database URL. `2d1ef80` | `backend/tests/test_settings.py::test_database_password_is_redacted_in_settings_diagnostics`. Red on plaintext diagnostics with a synthetic password. |
| Three-way match compared partial invoices against a whole purchase order | High | Tax and total were calculated using every ordered quantity. | Calculate expected subtotal and prorated tax from the invoiced quantities using `Decimal`. Round each matched PO item's allocated tax to cents with the existing Decimal rounding convention. `dc39607` | `backend/tests/purchasing/test_po_match.py::test_three_way_match_uses_only_invoiced_quantities`. The valid partial invoice failed and an inflated partial invoice produced no discrepancies before the fix. |
| Invalid storage metadata left a worker job running | Medium | Resolving a malformed storage key raised after the lease was committed, outside error handling. | Finish the job with `invalid_storage_key`, update the document and release the lease immediately. `166c386` | `backend/tests/extraction/test_jobs.py::test_invalid_storage_key_fails_job_without_leaving_a_lease`. Red on an uncaught `ValueError`. |
| Deleted or superseded invoices remained duplicate candidates | Medium | Reads trusted persisted matches, and candidate creation omitted the latest-version criterion. | Require both invoices to refer to active latest versions in findings and analytics, and apply that rule when creating matches. `9210516` | `backend/tests/audit/test_security.py::test_duplicate_findings_only_include_current_active_invoices`. Red for both deletion and replacement. Also checks analytics and newly stored matches. |
| Three-way match repeated the receipt query for every invoice line | Medium | Receipt totals were looked up within the invoice-line loop. | Aggregate by receipt item in one tenant-scoped query and reuse the totals. `801526d` | `backend/tests/purchasing/test_po_match.py::test_three_way_match_loads_receipts_once_for_multiple_lines`. Measured two receipt queries before and one after. |
| A delayed preview could render the previous invoice under the newly selected invoice title | Medium | The preview request continued after selection changed. | Abort in-flight preview fetches when the selection clears or another preview starts, and ignore canceled responses. `78d3b01` | `frontend/src/Documents.test.tsx`, “discards a preview response after the user selects another document”. Red when the old response created a blob URL. |
| `npm run typecheck` failed | Low | The TypeScript command existed inside the build script only. | Publish a typecheck script and reuse it from build. `e41e427` | `frontend/src/tooling.test.tsx`, “publishes the frontend typecheck command”. The shell command and test both failed before the fix. |

## Verification

| Suite or check | Final result |
|---|---|
| Backend pytest | 44 passed, 0 failed, 0 skipped. Statement coverage 89% (2,153 statements, 235 missed). |
| Backend Ruff | `ruff check . --no-cache` passed. |
| Backend mypy | `mypy app` passed on Windows and in Python 3.12 Docker after correcting a Decimal variable type flagged during verification. 50 source files checked. |
| Frontend Vitest | 12 passed, 0 failed, 0 skipped. |
| Frontend lint, typecheck and build | All three passed. Vite reported its existing chunk-size warning. |
| Docker and Playwright | 1 passed, 0 failed, 0 skipped in Chrome. The final isolated stack reported `/health` and `/ready` as healthy and Alembic at `0009_tenant_rls` (head). |

The full backend suite was rerun after each backend fix. The full component suite was rerun after each frontend fix. The final browser flow covered registration, email verification and login, upload, review and approval. Coverage was measured for the backend only.

## Audit notes

- FastAPI dependency inspection found authentication and permission dependencies on all 33 organization routes. Five other application routes require a signed-in user. Login, account recovery, refresh, logout and health routes were reviewed separately for their flow-specific checks. Tenant and role tests passed on the routes covered by the suite. An exhaustive endpoint-by-role matrix was not run.
- Tenant query review covered documents and versions, worker jobs, invoice validation and duplicate matches, approvals, purchasing, exports, analytics, and notification membership checks. PostgreSQL policies were present, but the live database role had superuser and bypass privileges. [Known issues](KNOWN_ISSUES.md) records that deployment finding and the follow-up.
- Money paths inspected used Python `Decimal`, PostgreSQL `Numeric` and string amounts in the UI. The checked float conversions were limited to timing, confidence and bounding boxes. The PO regression verifies cent rounding and mismatch reporting while leaving the declared amounts intact.
- PostgreSQL index catalog evidence and the outstanding order-list query pattern are in [Known issues](KNOWN_ISSUES.md). No production-scale query benchmark was run.
- An early QA traceback exposed the local PostgreSQL password in diagnostic output. The Settings fix masks future diagnostic output. Local credential rotation remains open.
