# Completion status and QA audit

Baseline commit `7249302`. The audit compares the original attached brief, M0–M9 and the previous `docs/DEFERRED.md`. Evidence refers to this audit unless noted. Tests use isolated schemas, synthetic documents and a separate QA stack. They are functional checks of this checkout.

## Completion estimate

Each feature row in the milestone matrix carries equal weight. DONE scores 1, PARTIAL scores 0.5 and MISSING or FAKE scores 0. Untested DONE counts as implemented but is shown separately from fully tested scope. Page, table and role rows corroborate the matrix without double counting. V2 is excluded.

- **MVP (M0–M6)** 72.7% (24/33 points), 15/33 fully tested.
- **V1 cumulative (M0–M8)** 72.4% (27.5/38 points), 16/38 fully tested.
- **Overall (M0–M9)** 73.3% (33/45 points), 18/45 fully tested.

**Status definitions.** DONE (tested) requires executable or direct runtime evidence for the stated scope. DONE (untested) indicates implementation or documentation without an exercised runtime path. PARTIAL identifies gaps in the requested implementation or verification. MISSING indicates absence of the requested feature. FAKE identifies runtime behavior presented as live but actually hardcoded or mocked. No FAKE items were identified in the inspected runtime features. Test doubles and synthetic fixtures are explicitly identified.

## Milestone checklist

| Feature | Status | Tests or evidence | Notes |
|---|---|---|---|
| M0 · Contributor guide, env template, architecture and Mermaid diagrams | DONE (untested) | File review | Documents present. No executable test for documentation. |
| M0 · Compose, React/FastAPI foundation, readiness and PostgreSQL migrations | DONE (tested) | Three HTTP 200 probes, live PostgreSQL catalog | Local Docker stack. |
| M0 · Ruff, mypy, pre-commit, Git ignores | PARTIAL | Static checks below | Pre-commit configuration present. Hooks not run during audit. |
| M0 · Windows local venv workflow | PARTIAL | Host pytest via isolated audit venv | The specified backend/.venv setup and standalone app workflow were not exercised. |
| M1 · Registration, login, logout, verification and reset | DONE (tested) | tests/auth/test_identity.py, browser workflow | Auth fixtures capture email tokens. Browser uses real MailHog for verification. |
| M1 · Argon2, short JWT, rotating httpOnly refresh and revocation | DONE (tested) | tests/auth/test_identity.py | Wrong-signature and expired tokens reject. Refresh replay revokes its session. |
| M1 · Role enforcement and tenant document, invoice-derived, audit and report reads | DONE (tested) | tests/audit/test_security.py, tests/auth | Invoice-derived findings, extraction and exports tested. No dedicated invoice detail/list API. |
| M1 · Rate limiting and cross-origin cookie protections | DONE (tested) | tests/auth/test_identity.py | Actual Redis limiter dependency and origin rejection. No distributed load test. |
| M1 · Tenant-query architecture and PostgreSQL row security | PARTIAL | tests/auth/test_tenant_rls.py | Non-owner document policy tested. Several routers issue SQL directly. Full production role setup untested. |
| M1 · Append-only audit with sensitive-action coverage | PARTIAL | tests/auth, tests/review, tests/metrics | Audit rows and review history tested. Not every sensitive action or mutation path is covered. |
| M2 · PDF/PNG/JPEG multipart upload, types and magic bytes | DONE (tested) | tests/documents, tests/audit/test_security.py | Renamed MZ fixture rejected. Full content parsing occurs during extraction. |
| M2 · Upload size and storage path confinement | DONE (tested) | tests/documents, tests/audit/test_security.py | Limit boundary on small configured cap. Real 25 MiB and chunked transfer stress not run. |
| M2 · Storage abstraction and optional ClamAV | PARTIAL | tests/documents: unavailable scanner | Private local volume and fail-closed hook. Live ClamAV malware scanning and production configuration unverified. |
| M2 · Versions, search, filters, pagination, details and deletion | DONE (tested) | tests/documents, component tests | Versions, query/pagination and soft deletion exercised. Docker file storage retained. |
| M2 · Preview and signed authorized download | DONE (tested) | tests/documents, tests/audit/test_security.py | Bearer plus 60-second X-Download-Ticket header, not a shareable signed URL. Visual PDF preview not rechecked. |
| M3 · Celery/Redis queue, LangGraph, job leases, progress and recovery | PARTIAL | Browser upload and tests/extraction | Real queue, exclusive claiming and idempotent completion tested. Exhaustive retries, stale lease recovery and per-step timeout matrix not run. |
| M3 · Digital PDF, corrupted PDF, scanned PDF/image and OCR | DONE (tested) | tests/extraction/test_workflow.py | Scanned PDF branch substitutes OCR response. Separate synthetic image executes real Tesseract in worker. |
| M3 · Classification across invoice, PO, receipt, contract and other | PARTIAL | tests/extraction, browser invoice | Heuristic categories implemented. No test for every class. |
| M3 · Provider adapter, LLM timeout and malformed response fallback | DONE (tested) | tests/extraction/test_workflow.py | Mocked HTTP/timeout. Local extraction fallback verified after bug fix. |
| M3 · Live Gemini integration | DONE (untested) | Source review | No live API call or credential used. Local provider is default. Adapter configured with key/model. |
| M3 · Invoice fields, evidence, bbox and line-item extraction | PARTIAL | tests/extraction and validation | Header fields and evidence. Local arbitrary-layout line items absent. Bbox generally null and local confidence is constant heuristic. |
| M3 · OpenCV preprocessing and pytesseract | MISSING | Dependency inventory | Pillow and Tesseract CLI substitute. |
| M3 · Integrated PO matching and risk stage in LangGraph | MISSING | Workflow source review | PO matching is an on-demand API. No standalone risk scoring stage. |
| M4 · Decimal storage, rounding, flags, and source preservation | DONE (tested) | tests/validation and tests/audit/test_finance.py | Half-even line comparison, currency scale, no silent rewriting. Line-item findings regression fixed. |
| M4 · Required fields, date ordering, GSTIN and tax checks | PARTIAL | tests/validation | Format/checksum and component totals tested. No independent rate/supply determination or authoritative GST register. |
| M4 · Vendor verification and locale settings | PARTIAL | tests/reporting, tests/purchasing | Local vendor register comparison. No end-to-end external vendor verification. |
| M4 · Exact and potential duplicate detection | DONE (tested) | tests/validation/test_duplicates.py and duplicate upload test | Uses hash and tenant-scoped PostgreSQL similarity. Confidence for potential matches is a fixed rule weight, not calibrated probability. |
| M5 · Review, edits, confirmation, comments, approval and history | DONE (tested) | tests/review, audit viewer permissions, component/browser tests | Edit history and explicit human approval tested. Viewer cannot approve. |
| M5 · Reject with reason and reprocessing | PARTIAL | Source review and approved reprocess denial | Positive rejection, reprocessing and recovery not covered end to end this audit. |
| M5 · Review preview layout, confidence badges and approval workflows | PARTIAL | Component review/queue tests | Embedded review; no configurable multi-stage workflow or complete badge coverage. |
| M6 · Real PostgreSQL analytics, trends and audit filters | DONE (tested) | tests/metrics and component tests | Fixture queries are DB-backed. Not every aggregate has dedicated regression coverage. |
| M6 · Synthetic PDF, PNG, degraded sample and explicit seeding | PARTIAL | Samples and seed flag inspection, real OCR test uses own image | Database demo seeding not rerun. |
| M6 · Frontend stack and app structure | PARTIAL | Component suite and Vite build | React/TS/Vite/Recharts and native forms. Tailwind, Router, TanStack Query, RHF and Zod absent. |
| M7 · Vendors, POs and manual/CSV goods receipts | PARTIAL | tests/purchasing, frontend views | Tenant-scoped create/read and CSV tested. Manual flow not tested separately. |
| M7 · Three-way matching and discrepancies | DONE (untested) | Matching source and UI entry inspection | No direct behavioral discrepancy fixture in this audit. No automatic matching in worker. |
| M8 · CSV/PDF exports, scope and latest-version consistency | DONE (tested) | tests/reporting, tests/audit | Cross-tenant denied in both formats; stale-version regression fixed. |
| M8 · In-app and approval email notifications | PARTIAL | tests/reporting | In-app marking tested. No final decision-to-MailHog email test in this audit. |
| M8 · Settings, member management and external AI consent/privacy | PARTIAL | tests/reporting, tests/auth, components | Settings and roles present. No live redaction/consent end-to-end. |
| M9 · Vitest, Testing Library, ESLint and TypeScript | DONE (tested) | 10 component/form tests; tooling results below | Fixtures mock HTTP. Do not infer live auth from UI testing. |
| M9 · Playwright browser workflow | DONE (tested) | Isolated Chrome result below | Uses actual QA database, Redis, OCR queue and MailHog. |
| M9 · Concurrency and performance | PARTIAL | tests/extraction/test_concurrency.py | Concurrent claim verified. No representative throughput, large PDF or load budget test. |
| M9 · GitHub Actions workflow | DONE (untested) | Workflow source inspection | Local commands rerun. No hosted Actions run or CI status claimed. |
| M9 · Production Compose, HTTPS/SMTP, deployment/migration/API docs | PARTIAL | Config and docs review | No production rollout, TLS/SMTP validation, backup restore or penetration test. |
| M9 · Structured logs and sensitive-data protection | PARTIAL | Health probes and code review | JSON logging configured. Comprehensive log redaction and adversarial data review not run. |
| M9 · Demo assets, demo video script and delivery docs | DONE (untested) | File inventory | Script available. No video recording asked or verified. |
| M9 · V2 scope excluded from implementation and recorded | DONE (untested) | docs/ROADMAP.md | Roadmap only, excluded from scoring. |

## Sixteen requested pages

Component tests use controlled HTTP fixtures. The E2E check exercises actual routes and services in the QA stack. Missing pages cannot have component tests.

| Feature | Status | Tests or evidence | Notes |
|---|---|---|---|
| Login | DONE (tested) | Component credentials and browser | Root auth view. |
| Registration | DONE (tested) | Native form test and browser | Registered and verified through MailHog. |
| Forgot Password | DONE (tested) | Component email format and backend reset | Browser did not run reset. |
| Dashboard | PARTIAL | Analytics workspace navigation test | No separate dashboard route. |
| Documents | DONE (tested) | Component list and browser upload | Embedded workspace. |
| Upload | PARTIAL | Component picker and browser upload | Embedded control, not separate page. |
| Document Details | PARTIAL | Component details test | Embedded panel. |
| Extraction Review | PARTIAL | Component findings and browser approve | Embedded review. No full confidence badge coverage. |
| Invoices | MISSING | Route/component inventory | Exports and derived findings exist. No dedicated invoice page or direct invoice list/detail API. |
| Purchase Orders | PARTIAL | Purchasing component records | Shared purchasing screen, not separate route. |
| Vendors | PARTIAL | Purchasing component records | Shared purchasing screen, not separate route. |
| Approval Center | PARTIAL | Queue filter component and browser approval | Queue filter rather than standalone center. |
| Analytics | DONE (tested) | DB integration and component graph view | Workspace tab. |
| Audit Logs | DONE (tested) | Tenant API and component event test | Workspace tab. |
| Organization Settings | DONE (tested) | Backend settings round-trip and component | Workspace tab. |
| User Management | PARTIAL | Component member list and API role updates | Embedded in settings. No standalone management screen. |

## Requested tables

The attached brief enumerates **22 named tables**, although the audit request says 21. **20 of 22** are physical tables. The live catalog returned 25 public tables including five supporting tables (`alembic_version`, `role_permissions`, `login_sessions`, `refresh_tokens`, `email_tokens`). DONE here means the table exists, not that every schema convention or query was validated. Roles and permissions use string keys, memberships and grants use composite keys, and timestamp columns are not standardized across the schema.

| Feature | Status | Tests or evidence | Notes |
|---|---|---|---|
| organizations | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| users | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| organization_members | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| roles | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| permissions | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| vendors | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| documents | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| document_versions | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| processing_jobs | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| extraction_results | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| extracted_fields | MISSING | Live catalog and schema inspection | Represented in extraction JSON. |
| invoices | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| invoice_line_items | MISSING | Live catalog and schema inspection | Represented in extraction JSON. |
| purchase_orders | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| purchase_order_items | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| goods_receipts | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| duplicate_matches | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| validation_issues | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| approval_workflows | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| approval_actions | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| audit_logs | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |
| notifications | DONE (tested) | Live PostgreSQL catalog and integration migrations | Physical table verified. |

## Five roles

| Feature | Status | Tests or evidence | Notes |
|---|---|---|---|
| Super Admin | DONE (tested) | tests/auth/test_identity.py | Global flag with cross-organization read access tested. |
| Organization Admin | DONE (tested) | tests/auth, tests/review, tests/audit | Organization creator, role assignment and approve tested. |
| Finance Manager | DONE (untested) | Role grants and routing inspection | Seeded organization role. Positive end-to-end role-specific flow not run. |
| Accountant | DONE (untested) | Role grants and routing inspection | Seeded organization role. Positive role-specific flow not run. |
| Viewer | DONE (tested) | tests/documents and tests/audit/test_security.py | Same-tenant read allowed; approve and delete denied. |

## Reproduced defects and fixes

| Bug | Regression result | Commit |
|---|---|---|
| Null Gemini candidate raised TypeError before fallback | Failed before fix; passed with mocked provider envelope and real local fallback | `01cb7ed` |
| Invalid line quantity, price and total were skipped | Failed before fix; passed with all three findings and unchanged source fields | `dbe7fd2` |
| Reports used a superseded invoice after a new version was uploaded | Failed before fix; passed with latest-version scoping | `305154e` |

## Verification results

- Existing baseline: **29 passed**, 2 dependency warnings in the Python 3.12 worker.
- Final audited checkout: **37 passed, 0 failed, 0 skipped**, 2 dependency warnings. Coverage.py with branch tracking reported **81% combined statement and branch coverage**.
- Targeted audit suite: **6 passed** on Windows. It exercises known good and denied tenant controls, signed ticket expiry, magic bytes, upload limits, path confinement, duplicate-file ingestion and Decimal preservation. The compatibility suite separately covered expired and wrong-signature JWTs, refresh replay, Redis throttling, GSTIN, corrupted PDF, scanned PDF via an OCR test double, real image OCR, concurrent claims and mocked LLM timeout. Baseline auth tests were rerun as part of the final suite.
- Frontend: **10 component/form tests passed** (8 added), ESLint and TypeScript/Vite build passed. Vite warned that the main minified chunk exceeded 500 kB. An initial test build error (a Playwright-only matcher option used in Testing Library) was corrected and retested.
- Playwright: **1 passed** in a separate Compose QA stack. Registration → real MailHog verification → login → upload → worker extraction → review → approval. QA containers were torn down. The main application containers were not replaced during the audit.
- Ruff passed. Strict mypy passed for 50 source files. The first container mount attempt could not initialize because a read-only project-root mount masked the storage mount point. Separate read-only app and tests mounts passed.
- Live main-stack direct health, readiness and frontend proxy health each returned **HTTP 200**. The PostgreSQL catalog comparison used the live development database. Fixture results came from temporary schemas.
- Not run: live Gemini, production TLS/relay and RLS-role deployment, hosted GitHub Actions, active ClamAV malware detection, representative load/25 MiB boundary tests and independent UI rendering for missing pages. Missing or unverified features are identified in the matrix.

## Top 10 remaining tasks

1. Verify and document production deployment with a non-owner API role, TLS, authenticated SMTP, backup and restore, and worker identity separation.
2. Add extracted-field and invoice-line-item tables with migration of existing JSON and a dedicated Invoices screen/API.
3. Execute tenant and role matrices across all reads and mutations, including Finance Manager and Accountant, and audit log coverage of sensitive actions.
4. Run live Gemini schema, opt-in, and redaction verification with authorized fixtures and no real financial documents.
5. Integrate PO matching/discrepancies and risk assessment into the worker flow and test purchase quantities, receipts, partial matches and tax together.
6. Implement configurable approval steps and add end-to-end rejection, reprocessing, concurrency and recovery coverage.
7. Test a real ClamAV deployment and add malicious/oversized fixture screening and chunked upload boundary tests.
8. Improve local table extraction, OCR preprocessing, evidence bounding boxes and confidence calibration.
9. Add representative performance, large PDF, retry/time-limit and reliability tests. Verify hosted CI and archive results.
10. Close the original frontend stack and navigation gaps, including standalone Dashboard, Upload, Document Details, Approval Center and separate administration views.
