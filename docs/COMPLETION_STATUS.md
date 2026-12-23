# Completion status

Audited against the original DocuMind AI brief and refreshed from the benchmark checkpoints, isolated browser/API corpus and OCR recovery tests. All reference data in the component tests is synthetic.

## Completion estimate

**Completion % = 100 × (DONE tested + DONE untested + 0.5 × PARTIAL) ÷ total in-scope milestone feature rows.** MISSING and FAKE are included in the denominator and score zero. Every feature row has equal weight. The frontend page, database table, role and security inventories provide evidence without additional points. V2 runtime is outside the scope. The tested count is shown separately. These are scope estimates. The final verification passed 406 backend tests with 92% combined statement and branch coverage, 50 Vitest tests, and eight isolated Playwright tests. Browser reruns are documented in the release checklist.

- **MVP (M0–M6) 77.1%** (27/35 points, 20/35 marked DONE and tested).
- **V1 cumulative (M0–M8) 78.8%** (31.5/40 points, 24/40 marked DONE and tested).
- **Overall (M0–M9) 79.2%** (38/48 points, 27/48 marked DONE and tested).

Classification moved from DONE to PARTIAL after the live corpus showed 11 mislabeled scanned receipts and photos. The milestone denominators and scoring weights are unchanged. The dashboard page was verified separately in the page inventory.

## Pre-release decision

**Private GitHub push GO. Production NO-GO.** Both local DB credentials were rotated, G663's arithmetic mismatch is advisory, and all four FATURA samples classify and reach validation. The four FATURA samples still have blocking findings from local field extraction. One HF OCR refresh timed out and used frozen extraction for validation. Hosted CI, production TLS and authenticated SMTP still require verification. The milestone score retains the weighted feature-row formula above. [Release checklist](RELEASE_CHECKLIST.md)

## M0–M9 feature checklist

| Feature | Milestone | Status | Test coverage | Notes |
|---|---|---|---|---|
| Contributor guide, env template and architecture diagrams | M0 | DONE (tested) | File inventory and Compose config smoke | Mermaid diagrams present. Docs reviewed. |
| Containerized foundation, health and Alembic | M0 | DONE (tested) | QA startup, health and readiness, PostgreSQL migrations | Cached local Compose and isolated QA stack. |
| Ruff, mypy, pre-commit, repository and ignore rules | M0 | PARTIAL | Ruff and mypy executed | Hooks configured. A standalone pre-commit run was not executed. |
| Windows host venv and Node workflow | M0 | PARTIAL | Windows npm commands and isolated Python tooling | Fresh backend/.venv standalone server setup was not rerun. |
| Registration, sign-in/out, email verification and reset | M1 | DONE (tested) | tests/auth/test_identity.py and Playwright | MailHog verification in browser. Password reset fixtures capture the token. |
| Password hashing, short access token, rotating httpOnly refresh, revocation | M1 | DONE (tested) | tests/auth/test_identity.py | Expired and invalid-signature tokens reject. Reuse revokes the session. |
| Five roles, permission dependencies and organization membership | M1 | DONE (tested) | tests/auth, tests/security | Finance Manager and Accountant tested on representative permitted and denied routes. |
| API tenant isolation and RLS deployment | M1 | PARTIAL | tests/auth/test_tenant_rls.py, tests/deployment, tests/security | Local Compose API is a restricted login. Cross-tenant workers still use the owner and not every tenant table has RLS. |
| Rate limiting, CORS allowlist and cookie origin checks | M1 | DONE (tested) | tests/auth/test_identity.py | Redis-backed limiter and rejected cross-origin cookie request tested. |
| Append-only audit and sensitive mutation coverage | M1 | PARTIAL | tests/auth/test_audit_append_only.py and tests/review | Database blocks UPDATE, DELETE and TRUNCATE. Exhaustive sensitive-mutation coverage remains open. |
| Document upload, drag and drop, PDF/PNG/JPEG magic bytes | M2 | DONE (tested) | tests/documents, tests/security and component tests | Inert renamed executable fixture rejected. |
| Document size, path confinement and authorized signed download | M2 | DONE (tested) | tests/documents and tests/security | Configured small limit, path confinement and ticket expiry covered. Ticket is signed and bearer-bound. |
| Local storage abstraction and ClamAV hook | M2 | PARTIAL | tests/documents: unavailable-scanner denial | Live scanner and optional container profile are unverified or absent. S3/MinIO adapters are outside local delivery. |
| Search, filters, metadata, versions, preview and soft delete | M2 | DONE (tested) | tests/documents and Documents preview regression | Version browsing and preview isolation covered. |
| Celery, Redis, LangGraph, progress, leases, idempotency and recovery | M3 | PARTIAL | tests/extraction and isolated Playwright | Exclusive claim, bounded OCR timeout retry and worker restart recovery verified. Full per-stage timeout and recovery matrix remains open. |
| Digital PDF, scanned PDF/image, OCR and corrupt input | M3 | DONE (tested) | tests/extraction/test_workflow.py | Bounded multi-variant OCR recovered 13/29 archived misses. The corpus also exercised real PDF and image OCR and corrupt and encrypted PDF handling. |
| Invoice, PO, receipt, contract and other classification | M3 | PARTIAL | Generated PDF tests and the 172-file API corpus | The corpus recorded 11 classification misses on scanned receipts and rotated photos. |
| Swappable provider, structured validation, timeout and fallback | M3 | DONE (tested) | tests/extraction/test_workflow.py | Gemini HTTP and timeout fixtures are mocked. Local fallback is exercised. |
| Live Gemini provider and default provider selection | M3 | PARTIAL | Live 100-invoice benchmark and provider regression | Gemini rerun processed 91/100. Persisted reason codes distinguish quota, transient errors and disabled opt-in. Local fallback and default tenant opt-in behavior remain. |
| Invoice fields, evidence positions and line-item extraction | M3 | PARTIAL | tests/extraction with generated invoice PDF and mocked provider | Header and clearly labeled four-column table values preserve page evidence. Arbitrary layouts, bbox coverage and confidence calibration remain incomplete. |
| Normalized extracted fields and invoice lines | M3 | DONE (tested) | tests/deployment/test_normalized_data.py, worker and live API tests | Migration backfills source and reviewed data. Transactional writes, signed-in tenant reads and Decimal amounts covered. |
| OpenCV and pytesseract preprocessing stack | M3 | MISSING | Dependency and OCR-path inventory | Pillow plus the Tesseract CLI are used. |
| Automatic PO matching and risk assessment in processing | M3 | DONE (tested) | tests/purchasing, tests/validation/test_risk.py, tests/review and UI checks | Worker stores deterministic risk levels and reasons after PO and duplicate checks. High-risk invoices stay in human review. |
| Decimal money, transaction writes, rounding and no silent correction | M4 | DONE (tested) | tests/validation, tests/audit/test_finance.py, PO regressions | PostgreSQL Numeric and Python Decimal. Reviewed edits are explicit. |
| Required fields, date logic, invoice rules, GSTIN and taxes | M4 | PARTIAL | tests/validation and repeatable Decimal fixtures | The frozen benchmark detected 16/16 injected faults after fixes. Frozen evaluation improved from 3/20 to 20/20. A separate 30-invoice set improved from 4/30 to 30/30. Tax-rate determination and broader layouts remain open. |
| Vendor verification and locale settings | M4 | PARTIAL | tests/reporting, vendor and PO tests | Uses tenant vendor register. External authoritative verification is unavailable. |
| Exact and potential duplicate detection, reason and confidence | M4 | DONE (tested) | tests/validation and tests/security | The frozen benchmark found 4/4 duplicate pairs via document warnings. Tenant and version scope are tested. Confidence remains a fixed rule weight. |
| Edits with history, confirmation, approvals and comments | M5 | DONE (tested) | tests/review, role tests and browser workflow | Written changes record actor, time, and old and new values. |
| Rejection reason and reprocessing to usable review state | M5 | DONE (tested) | tests/review: rejection and new-version job | Required reason, version history, persisted actions and successful re-extraction exercised. |
| Approval Center | M5 | DONE (tested) | Approval Center component tests and browser workflow | Role-aware confirmed queue backed by the documents endpoint. |
| Complete evidence presentation and configurable approvals | M5 | PARTIAL | Review components and threshold integration tests | Settings enforce a currency-specific threshold. At or below it, an Accountant submits. Above it, a Finance Manager must approve. Full field badges and arbitrary multi-step workflows remain open. |
| DB-backed dashboard metrics, charts and audit filters | M6 | DONE (tested) | tests/metrics and frontend component suite | Real aggregation. Broader metric cohort validation remains open. |
| Synthetic PDF, PNG, degraded scan and demo seed | M6 | PARTIAL | Explicit demo CLI fixture generation and real OCR test | Fixture generation executed. Optional demo account database seeding was not rerun. |
| Invoices register and access to source review | M6 | DONE (tested) | tests/security, component fixture and Playwright | Uses tenant-scoped active invoices, reviewed source fields and exact Decimal strings. |
| Frontend architecture and design requirements | M6 | PARTIAL | Component inventory and Vite build | React, TypeScript, Vite, Recharts and responsive CSS present. Sidebar routes, responsive layout and persistent light/dark/system theme were verified. Some specified frontend libraries and standalone detail workflows remain open. |
| Vendors, purchase orders, manual and CSV receipts | M7 | DONE (tested) | tests/purchasing and purchasing components | Manual and CSV writes, scoped reads, early CSV body cap and order-list batching covered. |
| Three-way quantity, receipt, price, tax and total discrepancies | M7 | DONE (tested) | tests/purchasing/test_po_match.py | Includes partial quantities, Decimal tax and total mismatches, and query-count regression. |
| CSV/PDF reports and latest-version scope | M8 | DONE (tested) | tests/reporting and tests/security | Both formats exercised; exports use persisted active invoice totals. |
| In-app and decision email notifications | M8 | DONE (tested) | tests/reporting, test_notifications.py and live MailHog Playwright check | Approval sends a real local email after opt-in. Durable SMTP refusal retries remain open. |
| Organization settings, members and external-AI opt-in/privacy | M8 | PARTIAL | tests/reporting, tests/auth and components | Tenant policy persists and adapter uses redaction hook. No credentialed provider privacy validation. |
| Frontend unit/component tools, lints and TypeScript build | M9 | DONE (tested) | Vitest, ESLint, typecheck and Vite | HTTP fixture responses are used in component tests only. |
| Playwright live browser workflow | M9 | DONE (tested) | Chrome on isolated Compose | Registration, MailHog verification, sign-in, upload, review, Approval Center, approval and invoice register. |
| Concurrency, edge-case and representative performance testing | M9 | PARTIAL | Concurrent claim, query-count and extraction regressions | 50 concurrent uploads and six worker-restart recoveries reached review. Sustained load, the exact upload boundary and the full retry matrix remain open. |
| GitHub Actions workflow | M9 | DONE (untested) | CI YAML parse, dedicated security command and equivalent local steps | The dedicated security gate is configured. This checkout has no Git remote and there was no hosted run. |
| Production Docker, TLS/SMTP, migrations and deployment/API docs | M9 | PARTIAL | Both Compose models validate; local QA started | Real production TLS, SMTP relay, failover and backup restore require an authorized environment. |
| Structured logging, secrets and parameterized application queries | M9 | PARTIAL | Source scan and Settings/SMTP regressions | Parameterized ORM queries and masked database secret covered. Full logging redaction and historic secret rotation remain open. |
| Demo assets and delivery documentation | M9 | DONE (tested) | Demo asset smoke and file inventory | Synthetic PDF and image assets generated. Demo script present; no recording was requested in the original brief. |
| V2 roadmap (document only) | M9 | DONE (untested) | docs/ROADMAP.md inventory | Documentation reviewed. Runtime V2 development is excluded from the brief. |

## Sixteen frontend pages

A workspace view counts as implemented when users can open it directly from navigation and it presents the requested data. Functionality embedded in a different view is marked partial where the original brief requested a distinct page.

| Feature | Milestone | Status | Test coverage | Notes |
|---|---|---|---|---|
| Login | M2 | DONE (tested) | Credentials component and browser | Authentication view. |
| Registration | M2 | DONE (tested) | Browser registration and MailHog verification | Separate route. |
| Forgot Password | M1 | DONE (tested) | Component email format and backend reset | Browser reset path unrun. |
| Dashboard | M6 | DONE (tested) | Enterprise UI component test and Playwright | Dedicated workspace route with API-backed counts and risk summary. |
| Documents | M2 | DONE (tested) | Documents component, backend and browser | List with search and pagination. |
| Upload | M2 | PARTIAL | Picker, size tests and browser | Embedded in Documents. |
| Document Details | M2 | PARTIAL | Components and document API | Embedded document detail panel. |
| Extraction Review | M5 | PARTIAL | Findings, edits and browser workflow | Embedded view with incomplete evidence display. |
| Invoices | M6 | DONE (tested) | Real API, component and live browser | Dedicated workspace view with pagination. |
| Purchase Orders | M7 | PARTIAL | API and fixture component | Shared Purchasing view. |
| Vendors | M7 | PARTIAL | API and fixture component | Shared Purchasing view. |
| Approval Center | M5 | DONE (tested) | Component and browser workflow | Dedicated role-aware workspace view. |
| Analytics | M6 | DONE (tested) | DB integration and fixture component | Real analytics workspace view. |
| Audit Logs | M6 | DONE (tested) | DB integration and fixture component | Scoped audit log view with filtering. |
| Organization Settings | M8 | DONE (tested) | DB round-trip and fixture component | Within Settings workspace. |
| User Management | M8 | PARTIAL | Role update integration and component | Member management is embedded in Settings. |

## Requested database tables

The attached brief actually lists **22 names**, although the audit request says 21. **22 of 22** are physical tables after migration `0010_normalized_invoice`. The initial local catalog contained 25 public tables. The schema at 0012_approval_threshold contains 27, including five supporting tables. See the [database inventory](database/README.md). This inventory verifies presence. UUID keys, foreign keys, indexes and timestamps were inspected separately. Some roles and grants use string or composite keys, and the timestamp convention is inconsistent.

| Feature | Milestone | Status | Test coverage | Notes |
|---|---|---|---|---|
| organizations | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| users | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| organization_members | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| roles | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| permissions | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| vendors | M7 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| documents | M2 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| document_versions | M2 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| processing_jobs | M3 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| extraction_results | M3 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| extracted_fields | M3 | DONE (tested) | Legacy backfill, worker persistence and live migration | Physical table holds source value and evidence per field. |
| invoices | M4 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| invoice_line_items | M4 | DONE (tested) | Legacy backfill, worker persistence and live API | Physical table holds normalized quantity and amounts plus source evidence. |
| purchase_orders | M7 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| purchase_order_items | M7 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| goods_receipts | M7 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| duplicate_matches | M4 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| validation_issues | M4 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| approval_workflows | M5 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| approval_actions | M5 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| audit_logs | M1 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |
| notifications | M8 | DONE (tested) | Live PostgreSQL catalog and test fixtures | Physical table exists. |

## Five roles

| Feature | Milestone | Status | Test coverage | Notes |
|---|---|---|---|---|
| Super Admin | M1 | DONE (tested) | tests/auth/test_identity.py | Global privilege and foreign-organization read tested. |
| Organization Admin | M1 | DONE (tested) | tests/auth, tests/review and Playwright | Tenant membership, approval and administration actions. |
| Finance Manager | M1 | DONE (tested) | tests/auth role matrix | Read, approve, vendor write and report allowed. Upload, delete and settings denied. |
| Accountant | M1 | DONE (tested) | tests/auth role matrix | Read and upload allowed. Approve, delete, vendor write, report and settings denied. |
| Viewer | M1 | DONE (tested) | tests/auth, tests/security and Approval Center component | Same-tenant reads allowed. Mutations and approval navigation denied. |

## Security inventory

| Feature | Milestone | Status | Test coverage | Notes |
|---|---|---|---|---|
| Backend route permissions and tenant predicates | M1 | DONE (tested) | Route dependency inventory, tests/auth and tests/security | Health/account-bootstrap paths are public by design. Tests sample reads and writes. The exhaustive route-role matrix remains open. |
| Restricted API SQL role plus database-side tenant guard | M1 | PARTIAL | tests/deployment and isolated runtime | Application login has no superuser or bypass privilege. Worker isolation remains open. |
| Magic bytes, safe names, file and CSV body limits | M2 | DONE (tested) | tests/documents, tests/security and tests/purchasing | Early multipart guard and local path scope tested. |
| Authorized signed file download and expiry | M2 | DONE (tested) | tests/security/test_tenant_and_files.py | Ticket and bearer are scoped to user and file version. |
| Scanner hook and real malware service verification | M2 | PARTIAL | tests/documents fail-closed test | No live ClamAV service verification. |
| Rate limiting, CORS and validation failure redaction | M1 | DONE (tested) | tests/auth | Redis and rejected foreign origin verified. |
| Parameterized application SQL and env-managed credentials | M9 | PARTIAL | Repository scan and password redaction regression | Credentials are sourced from env. Historic local database credential rotation remains open. |
| Sensitive action audit trail and financial log minimization | M9 | PARTIAL | Audit mutation tests, sanitized logging regressions | Append-only database table verified. Full production sensitive-data audit still pending. |

## Repository layout and connected views

The code uses domain modules. Some routers still execute SQL directly, and the original repository layout and infrastructure directories are only partially represented.

The runtime scan found no user-facing analytics or invoice records presented as live while backed by hardcoded data. Analytics, purchasing, reports, settings, review, approvals and the invoice register call their corresponding APIs. Static role visibility checks complement backend permission checks. The fixture components mock HTTP, and the demo generator requires `--demo`. Local extraction confidence and similarity confidence are rule values with known calibration gaps. They do not represent measured model probabilities.

## Current priority verification

| Priority | Evidence | Commit |
|---|---|---|
| Deterministic risk | Validation/review 19 passed, frontend components 11 passed. The worker leaves high-risk invoices in human review. | `08a4975` |
| Approval thresholds | Review/reporting 7 passed, frontend components 11 passed. Below, equal, above and different currency are covered. | `04dbb93` |
| Dedicated security | 10 passed. [Security test report](SECURITY_TEST_REPORT.md). | `8fa80b9` |
| Live Gemini | Skipped because the API key was absent. [Field-level report](GEMINI_LIVE_TEST_REPORT.md). | `d78e974` |
| Schema count | Fresh migrated inventory test passed. [Database inventory](database/README.md). | `75eedb8` |

## Executed checks

- Priority checks: risk and review 19 passed, approval and reporting 7 passed, dedicated security 10 passed, and deployment 3 passed.
- Backend final full suite: **82 passed**, 0 failed, 0 skipped. Coverage.py reported **89% combined statement and branch coverage** for `app`. Two existing dependency deprecation warnings remained. The initial run had one legacy migration-fixture failure, fixed in `f1b4fa6` before the clean rerun.
- Frontend: **15 Vitest tests passed**. ESLint, TypeScript and Vite build passed. Vite reported a 533.36 kB minified chunk, above its 500 kB warning threshold. Ruff and mypy passed (52 Python source files checked).
- Playwright final run: **1 passed** in Chrome against isolated PostgreSQL, Redis, Celery and MailHog. Verified checkout loaded real approval and normalized invoice data, including `50.00` unit price and `100.00` line total. The approval email reached the test inbox after opt-in.
- Docker used cached images with the current backend source, migrations and built frontend mounted into QA. The QA readiness check passed. The catalog returned `0012_approval_threshold` and 27 public tables. Earlier migration verification checked RLS on both normalized tables. The audit did not deploy the new checkout to production.
- Route inventory found authentication and permission dependencies on **35 tenant routes**. Local and production Compose models validated. Explicit demo mode generated the PDF and both PNG assets.
- Hosted Actions, live Gemini, live ClamAV, production TLS/SMTP, production backup/restore and representative load were not executed.

## Feature commits from this audit

| Commit | Scope |
|---|---|
| `1371c8d` | Finance Manager and Accountant permissions |
| `3a57108` | Supported document classifications |
| `5510e54` | Approval Center |
| `0f7bff7` | Append-only audit enforcement coverage |
| `218205a` | Reject and reprocess recovery |
| `b5d0217` | Tenant-scoped invoice register |
| `e46fbe3` | Worker PO discrepancy warnings |
| `73ee742` | Evidence-backed local invoice tables |
| `d6ff456` | Mocked Gemini privacy and evidence tests |
| `b952d95` | Real MailHog approval-email verification |
| `17c684a` | Normalized fields and line items, with migration and scoped reads |

## Top 10 remaining tasks

| Priority | Tier | Task |
|---|---|---|
| P0 | MVP | Complete retry budgets and per-stage timeout/recovery tests. Exercise risk scoring against more representative invoice layouts. |
| P0 | MVP | Improve local item-table extraction, evidence bounding boxes, and OCR preprocessing. Verify scanned layouts. |
| P1 | MVP | Complete configurable approval steps, role-aware field/line-item editing and evidence/decision history presentation. |
| P1 | MVP | Move the remaining legacy JSON readers onto normalized storage after reconciling representative historical records. |
| P1 | MVP | Complete standalone upload and a dedicated review page with full evidence. Verify the entire review workflow with keyboard navigation. |
| P1 | V1 | Separate vendor, purchase-order and member management pages. Reconcile receipts consumed across different invoices. |
| P1 | V1 | Verify decision email delivery and add durable retries for refused SMTP recipients. |
| P1 | Hardening | Separate worker and migration database roles and coordinate rotation of the historic local database credential. |
| P2 | Hardening | Verify live ClamAV, an authorized Gemini fixture, TLS and authenticated SMTP without sending real financial documents. |
| P2 | Hardening | Run hosted CI and representative load, upload boundary, backup/restore and disaster recovery checks. |

[Corpus failure audit](testing/E2E_REPORT.md) · [Deterministic benchmark comparison](benchmark/FIX_COMPARISON.md) · [Deferred scope and reasons](DEFERRED.md) · [Known defects and deployment findings](KNOWN_ISSUES.md)
[Security test report](SECURITY_TEST_REPORT.md) · [Validation, OCR and live Gemini hardening report](testing/HARDENING_REPORT.md) · [Previous Gemini benchmark](testing/GEMINI_100_REPORT.md) · [Database inventory](database/README.md) · [Production deployment guide](deployment/README.md)
