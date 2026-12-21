# Delivery status

M0 through M9 have local implementations covering Docker startup, account and organization access, document upload and versioning, OCR and extraction, financial checks, human review, analytics, purchasing, and reporting. Each milestone has a Git commit. Tests use isolated PostgreSQL schemas. The browser workflow uses a separate QA Compose stack.

## Remaining scope

- Validate live Gemini responses with an API key and an authorized test organization. CI uses local or mocked extraction.
- Test the production Compose configuration with a real non-owner PostgreSQL role, TLS, an authenticated SMTP relay, backups, and representative workloads. Local tests exercise the RLS policies with a temporary non-owner role.
- The browser uses React, Vite, Recharts, CSS, and native forms. Tailwind, React Router, TanStack Query, React Hook Form, and Zod from the original stack were not adopted.
- Extraction stores typed fields, evidence, and line items as JSON. Separate normalized extracted-field and invoice-line-item tables, and local line-item extraction for arbitrary layouts, remain pending.
- Image preparation uses Pillow and Tesseract. OpenCV preprocessing and full production ClamAV integration and verification remain pending. The ClamAV hook accepts an explicitly configured daemon.
- Purchasing compares reviewed invoice fields against order items and receipts on demand. Multi-level configurable approval workflows and automated PO matching during worker execution remain pending.
- The local stack stores files on disk. S3 and MinIO adapters remain future work. V2 work is listed in ROADMAP.md.

- Local Compose now provisions a non-owner API login for PostgreSQL tenant policies. Background workers still use the owner for cross-tenant job scheduling and delivery. Separating worker runtime grants from database ownership remains open.
