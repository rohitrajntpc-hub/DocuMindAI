# Architecture

M0 runs a React SPA behind Nginx and a FastAPI service. PostgreSQL stores application data, Redis will back background jobs and limits, and MailHog captures local email. Alembic enables PostgreSQL trigram similarity. Future components in the diagrams enter service in their respective milestones.

```mermaid
flowchart LR
  Browser --> Nginx
  Nginx --> API[FastAPI]
  API --> Services
  Services --> Repositories --> PostgreSQL
  Services --> Storage[Private document storage]
  Services --> Redis --> Celery --> LangGraph
  LangGraph --> OCR[Local OCR]
  LangGraph --> Gate[Tenant opt-in and redaction] --> LLM[External LLM]
  Services --> SMTP
```

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : grants
  USERS ||--o{ ORGANIZATION_MEMBERS : holds
  ROLES ||--o{ ORGANIZATION_MEMBERS : assigns
  ORGANIZATIONS ||--o{ DOCUMENTS : owns
  DOCUMENTS ||--o{ DOCUMENT_VERSIONS : contains
  DOCUMENT_VERSIONS ||--o{ PROCESSING_JOBS : queues
  PROCESSING_JOBS ||--o{ EXTRACTION_RESULTS : produces
  EXTRACTION_RESULTS ||--o{ EXTRACTED_FIELDS : records
  DOCUMENTS ||--o| INVOICES : represents
  INVOICES ||--o{ INVOICE_LINE_ITEMS : contains
  ORGANIZATIONS ||--o{ VENDORS : tracks
  VENDORS ||--o{ PURCHASE_ORDERS : receives
  PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : contains
  PURCHASE_ORDERS ||--o{ GOODS_RECEIPTS : receives
  DOCUMENTS ||--o{ VALIDATION_ISSUES : flags
  DOCUMENTS ||--o{ DUPLICATE_MATCHES : flags
  DOCUMENTS ||--o{ APPROVAL_ACTIONS : records
  APPROVAL_WORKFLOWS ||--o{ APPROVAL_ACTIONS : governs
  ORGANIZATIONS ||--o{ AUDIT_LOGS : retains
  ORGANIZATIONS ||--o{ NOTIFICATIONS : issues
```

## Requirements and risks

- Scope all tenant data access in repositories. Add RLS and integration tests against cross-tenant reads and writes.
- Keep files private. Limit input size and page count, validate actual file type, scan before OCR, and enforce processing time limits.
- Default to local processing. Apply tenant opt-in and redaction before transfer to an external LLM. Treat document text as untrusted input and validate every response.
- Retain field evidence and use deterministic Decimal arithmetic. Require an authorized person to approve financial decisions.
- Treat worker jobs as at-least-once. Use stable job identity, idempotent writes, transactional approval changes, and recoverable status transitions.
