# Test report for the 300-case plan

The initial checkout was `2048ed4`. Backend collection found 82 cases before edits. Vitest listed 15 and Playwright listed 1. All baseline tests remained in the repository. The [test plan](TEST_PLAN_300.md) targeted 300 cases across the three runners.

| Category | Planned | Written | Passed | Failed | Skipped | Commit |
|---|---:|---:|---:|---:|---:|---|
| Auth | 35 | 38 | 38 | 0 | 0 | `5ccc17d` |
| Tenant isolation and RBAC | 45 | 45 | 45 | 0 | 0 | `c835954` |
| File upload and storage | 25 | 25 | 25 | 0 | 0 | `04f83ba` |
| OCR and extraction | 30 | 30 | 30 | 0 | 0 | `a638166` |
| Financial validation | 40 | 40 | 40 | 0 | 0 | `9ba7a04` |
| Duplicate detection | 20 | 20 | 20 | 0 | 0 | `2fccdeb` |
| PO and three-way matching | 22 | 22 | 22 | 0 | 0 | `8ccce38` |
| Risk and approvals | 20 | 20 | 20 | 0 | 0 | `29e6655` |
| Audit and reports | 12 | 12 | 12 | 0 | 0 | `8cbf7fc` |
| Analytics | 8 | 8 | 8 | 0 | 0 | `b4319f7` |
| Concurrency and robustness | 8 | 8 | 8 | 0 | 0 | `33e70cd` |
| Frontend Vitest | 30 | 30 | 30 | 0 | 0 | `f0dd06b` |
| Playwright | 5 | 5 | 5 | 0 | 0 | `a2e6251` |
| **Total** | **300** | **303** | **303** | **0** | **0** | |

The auth matrix exceeded its planned count by three cases because its token and Redis boundary checks were each independently useful.

## Final runs

| Runner | Baseline cases | New cases | Final cases | Passed | Failed | Skipped | Coverage |
|---|---:|---:|---:|---:|---:|---:|---|
| Pytest | 82 | 268 | 350 | 350 | 0 | 0 | 93% statement and branch combined |
| Vitest | 15 | 30 | 45 | 45 | 0 | 0 | Unmeasured |
| Playwright | 1 | 5 | 6 | 6 | 0 | 0 | Unmeasured |
| **Total** | **98** | **303** | **401** | **401** | **0** | **0** | |

- Backend cases used Python 3.12, cached worker images, temporary PostgreSQL schemas, local Redis and synthetic inputs. The full run used `pytest --cov=app --cov-branch` with the local pytest-cov runner. Each backend category was run with its own `pytest -m <category>_matrix -x -q` selection.
- Frontend lint, typecheck, `npm run test` and production build passed. Vite retained its existing main-bundle-size warning.
- Playwright used isolated Docker services and Chrome. QA reused built images and mounted the current checkout. Gemini was disabled in QA and mocked in provider tests.
- Six timing-sensitive cases covering real OCR, competing approval/worker/version operations, and stale lease recovery passed in each of three fresh runs (**18/18 executions**). These repeats are excluded from test totals.
- Ruff and mypy passed. Pytest finished in 568.70 seconds and emitted two existing dependency deprecation warnings. The browser suite finished in 1.5 minutes.
- The final runs had no skipped or xfailed cases. The first browser attempt timed out in new tests on a test-side organization locator and was stopped. The corrected six-case suite passed.

## Bugs reproduced and fixed

| Bug | Severity | Regression | Fix commit |
|---|---|---|---|
| A deferred PostgreSQL integrity rejection left an orphan upload blob | Medium | `test_robustness_deferred_commit_rejection_leaves_no_orphan_blob` reproduced a real deferred-constraint failure. One existing file remained and the rejected file was removed after the fix. | `59e852d` |
| Document search kept a stale error after a successful reload | Low | `test_frontend_documents_recovered_search_clears_previous_list_error` passed after separating list errors from upload and preview errors. | `5bc7ddd` |

An initial audit expectation was corrected because organization-wide settings events have no separate target ID. Initial frontend assertion failures used a matcher absent from this Vitest setup. Both were test corrections.

## Uncovered areas

- Zod-based validation and a theme toggle are not implemented. The new frontend cases exercise native validation, request handling, and existing success and error messages.
- Live Gemini and a production ClamAV deployment were outside this synthetic run. Scanner failures use a controlled double, and provider tests fabricate responses.
- Actual network loss at database COMMIT, database failover, production SMTP delivery, role assignment at scale, and sustained large-document load were not exercised.
- Tests cover known document formats and generated, degraded and rotated fixtures. Arbitrary invoice layouts, broader OCR quality and languages, and production PDFs remain unmeasured.
- Browser verification covered the configured desktop Chrome profile. Cross-browser and device accessibility audits were not run.
