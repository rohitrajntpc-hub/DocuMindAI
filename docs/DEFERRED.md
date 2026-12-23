# Delivery status

M0–M9 have implementations in this checkout. [Completion status](COMPLETION_STATUS.md) records the original scope, executed tests, remaining gaps and priority. [Known issues](KNOWN_ISSUES.md) tracks verified defects and operational findings.

## Remaining scope and reasons

- **MVP data normalization.** The new tables backfill old versions and record future writes. Compatibility JSON remains in extraction and review. Switch the remaining readers only after reconciling representative historical records.
- **MVP extraction and risk.** The worker records deterministic PO discrepancies and leaves decisions to humans. The deterministic risk assessment records its reasons. Stage-specific timeout recovery, arbitrary-layout extraction, OpenCV and full bounding-box coverage remain unfinished. Clear headed local tables and provider fixtures cover a smaller supported input set.
- **MVP approvals and audit coverage.** The Approval Center applies the organization amount and currency threshold. Custom multi-stage routing beyond that threshold, comprehensive line-item/evidence editing and an exhaustive audit matrix require additional workflow configuration and UI work.
- **Frontend API coverage.** The Audit Log can resolve the signed-in actor and available document titles. The audit API supplies only IDs and timestamps for other actors and omits before/after field values. Purchasing shows receipts returned by successful submissions during the current page session. Historical receipts need a read endpoint. Risk and confidence appear where the existing APIs supply them. Documents and invoices sort the current server page.
- **V1 purchasing and notification durability.** Receipt quantities are matched per invoice. Cross-invoice consumption needs an allocation policy and concurrency control at approval. Approval email delivery was verified in MailHog. SMTP refusal retry state and production relay behavior need durable scheduling and verification.
- **Gemini and scanner integration.** The audit used synthetic content and a mocked Gemini HTTP response. Credentialed Gemini and live ClamAV checks require provisioned services and an authorized test environment. Local mode remains the default.
- **Deployment and CI.** Production TLS, authenticated SMTP, backup/restore, representative load and hosted Actions were not run. No Git remote was configured in this checkout. The audit validated production Compose syntax and ran local/QA services. Real deployment validation requires a target environment and credentials.
- **Database roles and credentials.** The local API uses a restricted login. The worker and migration runner still share the database owner. Dedicated worker grants and production credential rollout remain separate deployment work. The local database credentials were rotated during release verification.
- **Demo data and V2.** The explicit CLI generated PDF and PNG fixtures. Optional demo-account database insertion was not run during this audit. Storage uses a local filesystem backend. V2 features remain in [ROADMAP.md](ROADMAP.md).

## Pre-release follow-up

- Add independent evidence checks for scanned line arithmetic and improve FATURA-style classification. Release evidence is recorded in [Known limitations](KNOWN_LIMITATIONS.md).
- Verify the actual production reverse proxy, authenticated SMTP relay, account quotas and operational alert thresholds in an authorized deployment. Local configuration and fixture checks cannot certify a live environment.
- Keep unpaid Gemini restricted to synthetic or public approved data. Tenant opt-in is off by default. [Gemini API terms](https://ai.google.dev/gemini-api/terms#data-use-unpaid)
