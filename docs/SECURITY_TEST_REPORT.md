# Security test report

Ran `pytest tests/security -x -q -v --tb=short` with the PowerShell Docker runner against Python 3.12, PostgreSQL and Redis. The tests used synthetic accounts and temporary tenant schemas.

**10 passed, 0 failed, 0 skipped** in 9.23 seconds. Two existing dependency deprecation warnings were emitted.

| Security check | Dedicated test | Verified behavior | Prior coverage |
|---|---|---|---|
| Cross-tenant document, invoice, audit log and report | `test_tenant_and_files.py::test_audit_tenant_boundary_for_documents_invoice_data_audit_and_exports` | Foreign organization access returns 403 for documents, findings, extraction, invoice register, invoice lines, audit, CSV and PDF reports. A foreign ID under the caller's scope returns 404 and its invoice is absent from the caller's register. | Former `tests/audit/test_security.py` case, extended with direct invoice endpoints. |
| Viewer approval and deletion | `test_tenant_and_files.py::test_audit_viewer_cannot_approve_or_delete` | Same-tenant read succeeds. Both mutations return 403 and the document remains confirmed. | Former audit suite, also covered by broader permission checks in `tests/auth/test_identity.py`. |
| JWT tampering | `test_tokens.py::test_modified_access_token_is_rejected` | A modified fixture signature returns 401. Original signed token succeeds. | `tests/auth/test_identity.py::test_expired_and_invalid_signature_rejected`. |
| JWT expiry | `test_tokens.py::test_expired_access_token_is_rejected` | Expired fixture issued using the normal token encoder returns 401. Current token succeeds. | `tests/auth/test_identity.py::test_expired_and_invalid_signature_rejected`. |
| Refresh token reuse | `test_tokens.py::test_reused_refresh_token_revokes_rotated_session` | Replayed original refresh token returns 401 and revokes the session for the post-rotation access token. | `tests/auth/test_identity.py::test_refresh_rotation_and_replay_revocation`. |
| Fake file extension | `test_tenant_and_files.py::test_upload_rejects_fake_pdf_and_oversize_and_confines_paths` | An inert MZ fixture labeled PDF returns 415 and creates no stored file. | Former audit suite and `tests/documents/test_documents.py`. |
| Path traversal | Same upload and confinement test | Traversal-like upload name is normalized to its basename. Storage rejects an out-of-root key. | Former audit suite and document storage checks. |
| Oversized file | Same upload and confinement test | Configured size boundary returns 413 and creates no stored file. | Former audit suite and `tests/documents/test_documents.py`. CSV pre-parser bounds also covered by `tests/purchasing/test_purchasing.py`. |
| Signed download expiry | `test_tenant_and_files.py::test_audit_download_ticket_expires` | Fresh signed ticket succeeds. Expired ticket returns 403. Downloads require the authenticated bearer and version-scoped ticket. | Former audit suite and protected document-download checks. |

The suite also exercises active-invoice scoping and duplicate warnings after deletion and replacement. Separate tests cover Redis rate limiting, rejected cross-origin cookie requests, and database row isolation with the restricted API login.

## Fresh-clone pre-release verification

The expanded selection ran against disposable PostgreSQL and Redis using `pytest tests/security tests/auth tests/deployment tests/matrix/test_tenant_matrix.py tests/matrix/test_auth_matrix.py -q`. The first run had 117 passes and two failures on the analytics endpoint. SQLAlchemy needed to materialize result rows before constructing the fallback count mapping. Commit `4b112ad` corrected both failures. The repeated selection passed **119/119**, with zero failures and skips, in 445.08 seconds.

| Check | Result | Evidence |
| --- | --- | --- |
| Tenant isolation | Pass | Foreign-resource and scoped list checks for documents, invoices, vendors, purchase orders, audit logs, reports, notifications and signed downloads. |
| Backend role permissions | Pass | Five roles across seven major operations. Viewer is denied approval and deletion. |
| Tokens and session | Pass | Modified and expired tokens rejected. Refresh reuse revokes the rotated session. Redis authentication rate limit exercised. |
| Files and download | Pass | Fake PDF bytes rejected, traversal confined, oversized uploads rejected, and expired signed downloads denied. |
| Production settings | Pass locally | Unsafe production settings rejected, cookie flags verified, foreign origins denied, and HTTP errors omit stack traces. |
| Running configuration | Pass locally | Fresh frontend health proxy HTTP 200 with browser security headers. API debug false. External TLS and production SMTP were outside the local run. |

The pattern scan reported zero gated history matches. Twelve historical locations were ordinary test-fixture literals. Disposable stack logs yielded zero matches. The subsequent release reset rotated both local database roles. The exact old values did not occur in reachable or reflog Git history before rotation. [Release checklist](RELEASE_CHECKLIST.md)
