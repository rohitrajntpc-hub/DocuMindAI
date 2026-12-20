# Milestone status

- M0 is verified with the standard Docker Compose images.
- M1 implements email verification, password reset, revocable rotating sessions, organization RBAC, rate limiting, and append-only audit records. Organization queries enforce tenant membership in the API and repository. Database-level row security and production deployment hardening remain pending.
- M2 implements upload, search, signed tenant-scoped downloads, version history, preview, soft deletion, and an optional malware scan hook.
- M3 implements local OCR, job recovery, field evidence, and an opt-in Gemini adapter. Live Gemini calls have not been exercised.
- M4 through M9 are pending. See the architecture and roadmap for the planned pipeline, review, analytics, purchasing, reporting, and delivery.
