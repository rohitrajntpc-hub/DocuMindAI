# API

FastAPI serves OpenAPI at /openapi.json and Swagger UI at /docs. Local access is on port 8000, while the frontend proxies API calls under /api. Use a Bearer access token for protected operations and include the organization ID in the route.

- /auth covers account registration, verification, password reset, login, refresh, logout, and profile.
- /organizations/{organization_id}/documents covers uploads, versions, signed downloads, extraction, findings, and review.
- /organizations/{organization_id}/analytics and /audit provide data-backed dashboard and audit queries.
- /organizations/{organization_id}/purchasing covers vendors, purchase orders, goods receipts, and three-way matching.
- /organizations/{organization_id}/settings and /members manage organization data policy and membership.
- /organizations/{organization_id}/reports/invoices/csv and /pdf export the current organization invoice report.

Request throttling can return HTTP 429. Authenticated access to a different organization returns HTTP 403. File downloads require both an authenticated user and a 60-second ticket scoped to a file version.
- GET /organizations/{organization_id}/invoices lists active, tenant-scoped invoices with limit and offset pagination. Invoice totals are serialized as decimal strings.
- GET /organizations/{organization_id}/invoices/{document_id}/lines returns normalized line items, decimal strings, and their original evidence for an active invoice.
