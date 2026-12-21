# Database inventory

The original specification enumerates **22 product tables**. The earlier count of 21 is one short. The 22nd named table in the brief is **`notifications`**, which stores organization-scoped document decisions. It tracks the recipient, document, read time and email delivery timestamp for M8.

| Scope | Tables |
|---|---|
| Identity and audit | `organizations`, `users`, `organization_members`, `roles`, `permissions`, `audit_logs` |
| Documents and extraction | `documents`, `document_versions`, `processing_jobs`, `extraction_results`, `extracted_fields` |
| Invoices and validation | `invoices`, `invoice_line_items`, `validation_issues`, `duplicate_matches` |
| Purchasing | `vendors`, `purchase_orders`, `purchase_order_items`, `goods_receipts` |
| Approval and delivery | `approval_workflows`, `approval_actions`, `notifications` |

A schema at migration `0012_approval_threshold` also contains five supporting tables.

| Supporting table | Purpose |
|---|---|
| `alembic_version` | Records the installed migration revision. |
| `role_permissions` | Maps application roles to permission grants. |
| `login_sessions` | Tracks authentication sessions and revocation. |
| `refresh_tokens` | Tracks rotating refresh credentials and reuse. |
| `email_tokens` | Tracks account verification and password-reset credentials. |

**Verified inventory: 22 product tables + 5 supporting tables = 27 physical tables.** `tests/deployment/test_database_inventory.py` inspected a fresh migrated PostgreSQL schema and matched the exact table names.
