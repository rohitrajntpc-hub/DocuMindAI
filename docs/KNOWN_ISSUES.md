# Known issues

These findings apply to the checkout and local Compose configuration exercised during the debugging pass.

| Severity | Issue | Evidence and reason it remains open |
|---|---|---|
| Medium | Background jobs still use the PostgreSQL owner | Local Compose now uses a restricted API login. The migration runner and cross-tenant workers still share the database owner. A separate worker login with limited table grants remains open. |
| High | Local database credential rotation is pending | An early failing QA traceback rendered the live Settings object and exposed its database password in diagnostic output. The masking regression is fixed. Credential rotation and any retained-log cleanup require coordinated changes to PostgreSQL and all running clients. |
| Medium | An ambiguous database commit still needs storage reconciliation | A definite deferred-constraint failure now rolls back and cleans up the uploaded blob, verified in `test_robustness_deferred_commit_rejection_leaves_no_orphan_blob`. Lost connections with an unknown commit outcome still need reconciliation to avoid deleting a committed file. |
| Medium | PO matching does not reconcile quantities billed across different invoices | The report scopes received and ordered quantities to the invoice being checked. It does not consume quantities across invoices or reconcile residual cents across split invoices. This requires an allocation policy and transaction rules at approval. |
| Medium | SMTP refusal backlog can still block later delivery when it fills a batch | A refused recipient no longer exposes its address or prevents the next eligible email in the same bounded batch. Refused rows remain pending. Ten older refusals can repeatedly occupy the ten-attempt limit. Durable retry scheduling and a terminal failure state require a schema and delivery policy decision. |
| Low | Composite indexes for several tenant lookups are absent | The live PostgreSQL catalog lacks an index on `validation_issues(organization_id, invoice_id)`, an index ordered by `audit_logs(organization_id, created_at, id)`, and a pending-notification index ordered by creation time. The catalog confirms absence. Query cost and migration benefit at production scale were not measured. |
| Low | Dependency and bundle warnings remain | Backend tests emit Starlette/AnyIO and LangGraph/LangChain deprecation warnings. The Vite build warns that the 628.88 kB minified JavaScript chunk exceeds 500 kB. Dependency upgrades and bundle splitting are separate changes. |

## Findings from exploratory testing

| Severity | Issue | Evidence and reason it remains open |
|---|---|---|
| Major | Invalid PDFs reach asynchronous processing | Corrupt and password-protected PDFs were accepted before failing in the worker. The UI now explicitly reports pending processing. Early structural rejection and file-specific recovery guidance remain open. See [human evidence](testing/HUMAN_TEST_REPORT.md). |
| Major | OCR failures and weak classification on raster inputs | The worker now retries OCR subprocess timeouts within its existing attempt budget. Raster text transcription and classification gaps remain. The archived OCR error code grouped timeouts with other failures. See [corpus results](testing/E2E_REPORT.md). |
| Major | Review evidence can differ from the source | Some normalized snippets did not appear in the independent reference text. The results distinguish missing reference text from a mismatch. The audited mismatches came from OCR transcription, chiefly GSTIN characters. The exact evidence check remains strict. |
| UX note | Membership setup requires the recipient to register first | The membership editor assigned roles to verified accounts for all three members. The initial setup does not provide a recipient invitation workflow. |
| UX note | Audit review lacks complete actor labels and local time reconciliation | The interface shows unavailable identities and labels date filters UTC. IST and per-action report reconciliation were not verified. |

## Pre-release issues

| Severity | Issue | Verified evidence |
|---|---|---|
| High | A clean scanned invoice receives a blocking arithmetic flag | The clean replay flagged G663. The OCR transcript repeated the unit amount in the line-total position. Independent checks still need to distinguish transcription errors from genuine printed inconsistencies. |
| Medium | Pillow advisory has no fixed release | The rebuilt backend audit reports Pillow 13.0.0 under CVE-2026-137940. The published severity is moderate. The app uses normal image-processing operations and does not invoke the affected ImageMath operations. [Advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) |
| Medium | Nine npm advisories remain | The final npm audit reports nine moderate advisories and zero high or critical after upgrading Vitest and jsdom. |
| Medium | FATURA format still bypasses invoice validation | Four labeled FATURA samples in the replay were classified as other. See the release validation denominator and the known limitations. |
