# Milestone status

- M0 is verified with the standard Docker Compose images.
- M1 implements email verification, password reset, revocable rotating sessions, organization RBAC, rate limiting, and append-only audit records. Organization queries enforce tenant membership in the API and repository. Database-level row security and production deployment hardening remain pending.
- M2 implements upload, search, signed tenant-scoped downloads, version history, preview, soft deletion, and an optional malware scan hook.
- M3 implements local OCR, job recovery, field evidence, and an opt-in Gemini adapter. Live Gemini calls have not been exercised.
- M4 implements deterministic Decimal, date, GSTIN and tax checks, plus tenant-scoped duplicate detection. Vendor register verification is pending M7.
- M5 implements field corrections, human confirmation and approval, comments, rejection reasons, reprocessing, and immutable review history.
- M6 implements real-data analytics, Recharts trends, a tenant audit viewer, and explicit demo generation.
- M7 implements vendors, purchase orders, manual and CSV receipts, and on-demand three-way discrepancy reports.
- M8 implements CSV/PDF invoice reports, organization settings and membership management, and in-app and opt-in email notifications.
- M9 delivery checks are in progress. See the architecture and roadmap for the planned pipeline, review, analytics, purchasing, reporting, and delivery.
