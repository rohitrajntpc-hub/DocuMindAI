# Known issues

These findings apply to the checkout and local Compose configuration exercised during the debugging pass.

| Severity | Issue | Evidence and reason it remains open |
|---|---|---|
| Medium | Background jobs still use the PostgreSQL owner | Local Compose now uses a restricted API login. The migration runner and cross-tenant workers still share the database owner. A separate worker login with limited table grants remains open. |
| High | Local database credential rotation is pending | An early failing QA traceback rendered the live Settings object and exposed its database password in diagnostic output. The masking regression is fixed. Credential rotation and any retained-log cleanup require coordinated changes to PostgreSQL and all running clients. |
| Medium | An ambiguous database commit still needs storage reconciliation | A definite deferred-constraint failure now rolls back and cleans up the uploaded blob, verified in `test_robustness_deferred_commit_rejection_leaves_no_orphan_blob`. Lost connections with an unknown commit outcome still need reconciliation to avoid deleting a committed file. |
| Medium | PO matching does not reconcile quantities billed across different invoices | The report scopes received and ordered quantities to the invoice being checked. It does not consume quantities across invoices or reconcile residual cents across split invoices. This requires an allocation policy and transaction rules at approval. |
| Medium | SMTP refusal backlog can still block later delivery when it fills a batch | A refused recipient no longer exposes its address or prevents the next eligible email in the same bounded batch. Refused rows remain pending. Ten older refusals can repeatedly occupy the ten-attempt limit. Durable retry scheduling and a terminal failure state require a schema and delivery policy decision. |
| Low | Composite indexes for several tenant lookups are absent | The live PostgreSQL catalog lacks an index on `validation_issues(organization_id, invoice_id)`, an index ordered by `audit_logs(organization_id, created_at, id)`, and a pending-notification index ordered by creation time. The catalog confirms absence. Query cost and migration benefit at production scale were not measured. |
| Low | Dependency and bundle warnings remain | Backend tests emit Starlette/AnyIO and LangGraph/LangChain deprecation warnings. The Vite build warns that the 529.62 kB minified JavaScript chunk exceeds 500 kB. Dependency upgrades and bundle splitting are separate changes. |
