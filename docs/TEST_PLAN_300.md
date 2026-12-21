# Test plan for 300 new cases

Baseline collection used `pytest --collect-only -q` in the cached Python 3.12 worker and collected **82 backend cases**. The separate baseline collections found **15 Vitest cases** and **1 Playwright case**. The baseline suite stays in place. The requested category maxima add up to 345 with five browser cases, so this plan targets 300 across the three runners while retaining all categories.

| Category | Planned | Scenarios |
|---|---:|---|
| Auth | 35 | Registration shape and persistence, credentials, token expiry/scope/rotation, session revocation and limiter limits |
| Tenant isolation and RBAC | 45 | Role/action combinations, cross-organization resources, multi-role users and escalation |
| File upload and storage | 25 | Signature and size boundaries, names, scanner failure, storage integrity and protected downloads |
| OCR and extraction | 30 | Real synthetic documents, OCR paths, mocked Gemini error/schema/redaction and worker state |
| Financial validation | 40 | Exact decimal, date and identifier formats, checksum, GST arithmetic, line computations and source preservation |
| Duplicate detection | 20 | Match rules, date/amount edges, tenant and version lifecycle, persisted explanations |
| PO and three-way matching | 22 | Tenant scoping, quantity/receipt/price/tax/currency and normalized line identity |
| Risk and approvals | 20 | Risk combinations, threshold and role gates, audit history and transition conflicts |
| Audit and reports | 12 | Database events, histories, integrity, CSV/PDF payloads and scoping |
| Analytics | 8 | Empty and seeded aggregates, trends, currency, retention and tenancy |
| Concurrency and robustness | 8 | Parallel uploads/claims/decisions, atomic outcomes and sanitized logs |
| Frontend Vitest | 30 | Supported screen/role/form and async states with mocked HTTP |
| Playwright | 5 | Separate browser checks on an isolated cached Compose stack |
| **Total** | **300** | Parametrized cases count as separate scenarios. |

Backend groups use category markers plus the `security`, `financial`, `pipeline`, `api` and `edge` markers. Vitest is the frontend runner and Playwright covers live browser behavior. Local invoice fixtures are synthetic. External LLM requests are blocked in the new backend suite and provider scenarios use explicit HTTP doubles. Backend tests use temporary PostgreSQL schemas and the browser uses the isolated QA stack. Results record actual selected, passed, failed and skipped counts. Zod and theme controls are absent from the current frontend and are tracked as coverage gaps.
