# Multi-source black-box E2E

The isolated Compose project used a newly created PostgreSQL volume, five accounts registered through the browser, and the Accountant role for API uploads. The UI runs and API runs used the test-only frontend at port 15173 and MailHog at 18025.

| Metric | Observed |
| --- | --- |
| Corpus documents | 172 |
| Terminal checkpoints | 172/172 (100.0%, 95% Wilson CI 97.8%–100.0%) |
| Passed scripted document assertions | 135/172 (78.5%, 95% Wilson CI 71.8%–84.0%) |
| Failed scripted document assertions | 37/172 (21.5%, 95% Wilson CI 16.0%–28.2%) |
| failed | 8/172 (4.7%, 95% Wilson CI 2.4%–8.9%) |
| needs_review | 160/172 (93.0%, 95% Wilson CI 88.2%–96.0%) |
| upload rejected | 4/172 (2.3%, 95% Wilson CI 0.9%–5.8%) |

The document result combines classification, known-absent fields, evidence support where a reference exists, changed printed money values and labeled validation faults. Known-present extraction misses are tracked separately. Files with no reference transcript are excluded from snippet verification. Wilson intervals are descriptive. Variants of the same document can be correlated.

## Audit of the 37 original failures

Each failed checkpoint appears in one category. The four synchronous upload rejections already passed the original run. The two valid worker rejections appear under test error because the runner marked them as failures.

| Category | Count | Examples and evidence |
| --- | ---: | --- |
| Expected reject | 0 | No correctly scored rejection was in the failure set. Invalid suffix content, empty input, plain text and oversized input already passed. |
| Real bug | 6 | katana-B180 through katana-B185 ended with `ocr_unavailable` and no retry. Four of the six reproduced a subprocess timeout with six simultaneous OCR requests at 0.75 CPU. The archived generic status does not identify the exact exception for each original failure. |
| OCR limitation | 29 | 18 OCR evidence mismatches, chiefly misread GSTIN characters such as B403 and B447. Eight scanned receipt headings were lost in OCR, such as B462 and B468. Three rotated photos had degraded heading and metadata text, such as photo-1 and photo-3. |
| Test error | 2 | corrupt returned `invalid_pdf` and locked returned `encrypted_pdf`. Both matched the declared pipeline-stage rejection. The original runner failed any file accepted by the upload endpoint, even when the worker rejected it correctly. |

The 18 evidence cases were B403, B407, B410, B411, B419, B422, B431, B434, B438, B443, B446, B447, B455, B458, B482, B487, B491 and photo-2. The eight receipt classification cases were B462, B463, B466, B468, B472, B474, B478 and B480. The photo classification cases were photo-1, photo-3 and photo-5. Evidence still needs an exact normalized snippet on the recorded page.

| Check | Verified result |
| --- | --- |
| Historical outcome | 135/172 pass and 37/172 fail |
| Historical outcome after correcting the two scoring errors | 137/172 pass (79.7%, 95% Wilson CI 73.0%–85.0%) and 35/172 fail. The original checkpoints are preserved. |
| OCR timeout root-cause fix | `543b5b0`. Tesseract deadlines now use the existing bounded worker retry. Two regression cases failed before the fix and passed after it. They check retry while attempts remain and terminal failure after the budget is exhausted. |
| Corpus runner scoring fix | `34075c7`. Both negative fixtures and the rate-limit case failed as expected on the old runner. All five harness tests passed after the fix. |
| Fresh API retest | 6/6 originally failed Katana files reached review and passed the runner checks with three concurrent clients. 6/6 negative inputs correctly rejected, four at upload and two at processing. The fresh run covered these 12 fixtures at normal CPU allocation. |

Final backend regression passed 359 tests with two dependency warnings in 242.69 seconds. Ruff, mypy and all five standalone corpus-harness tests passed.

The three earlier deterministic fixes were confirmed by re-scoring the saved 300-document baseline and final after checkpoints. The historical audit skipped Gemini because the key was absent. The follow-up measured the configured provider on a new 100-document set. See the [live Gemini report](GEMINI_100_REPORT.md). See the [benchmark comparison](../benchmark/FIX_COMPARISON.md).

See the [OCR, negative fixtures and 40 new validation faults follow-up](OCR_VALIDATION_FOLLOWUP.md).

## Segments

| Dimension | Segment | Document assertions passed |
| --- | --- | --- |
| kind | contract | 4/4 (100.0%, 95% Wilson CI 51.0%–100.0%) |
| kind | invoice | 102/129 (79.1%, 95% Wilson CI 71.3%–85.2%) |
| kind | negative | 4/6 (66.7%, 95% Wilson CI 30.0%–90.3%) |
| kind | other | 9/9 (100.0%, 95% Wilson CI 70.1%–100.0%) |
| kind | purchase_order | 4/4 (100.0%, 95% Wilson CI 51.0%–100.0%) |
| kind | receipt | 12/20 (60.0%, 95% Wilson CI 38.7%–78.1%) |
| language | English | 133/170 (78.2%, 95% Wilson CI 71.4%–83.8%) |
| language | Hindi | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) |
| language | Hindi and English | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) |
| mode | digital | 63/65 (96.9%, 95% Wilson CI 89.5%–99.2%) |
| mode | photo | 3/7 (42.9%, 95% Wilson CI 15.8%–75.0%) |
| mode | scanned | 69/100 (69.0%, 95% Wilson CI 59.4%–77.2%) |
| source | Generated | 91/122 (74.6%, 95% Wilson CI 66.2%–81.5%) |
| source | Katana ML validation | 43/49 (87.8%, 95% Wilson CI 75.8%–94.3%) |
| source | Sparksuite MIT template | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) |

## Tenant and role checks

| Check | Expected denial | HTTP counts |
| --- | --- | --- |
| Foreign tenant /audit | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) | {403: 1} |
| Foreign tenant /invoices | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) | {403: 1} |
| Foreign tenant /reports/invoices/csv | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) | {403: 1} |
| Foreign tenant /reports/invoices/pdf | 1/1 (100.0%, 95% Wilson CI 20.7%–100.0%) | {403: 1} |
| foreign_document | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |
| foreign_download | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |
| foreign_invoice | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |
| viewer_approve | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |
| viewer_delete | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |
| viewer_edit | 168/168 (100.0%, 95% Wilson CI 97.8%–100.0%) | {403: 168} |

Individual document, invoice-line and download-ticket requests each use the recorded document ID. Report and audit requests are workspace-scoped. The suite used valid local accounts for access decisions.

## Concurrency and ticket expiry

| Check | Observed |
| --- | --- |
| initial | needs_review |
| valid_ticket_http | 200 |
| parallel_reprocess_http | [409, 200] |
| state_after_reprocess | needs_review |
| accountant_approve_http | 403 |
| confirm_http | 200 |
| parallel_approve_http | [200, 409] |
| final | approved |
| approval_count | 1 |
| expired_ticket_http | 403 |

Load used 50 concurrent clients. 50/50 (100.0%, 95% Wilson CI 92.9%–100.0%) reached review in 84.74 seconds wall time.

Recovery-fresh used 6 concurrent clients. 6/6 (100.0%, 95% Wilson CI 61.0%–100.0%) reached review in 27.01 seconds wall time.
Uploaded before worker restart with the worker stopped: 6.

Confirmed-absent fields returned as null: 495/495 (100.0%, 95% Wilson CI 99.2%–100.0%). Evidence snippets supported by the generated reference: 775/793 (97.7%, 95% Wilson CI 96.4%–98.6%). Each denominator reflects only the fields scored by its check.

## Most frequent observed failure patterns

| Observed pattern | Count | Up to three fixture examples |
| --- | --- | --- |
| Missing or different extracted subtotal | 53 | katana-B161, katana-B162, katana-B163 |
| Missing or different extracted tax_amount | 53 | katana-B161, katana-B162, katana-B163 |
| Missing or different extracted total | 53 | katana-B161, katana-B162, katana-B163 |
| Missing or different extracted vendor_gstin | 21 | B403, B407, B410 |
| evidence_not_in_reference | 18 | B403, B407, B410 |
| Missing or different extracted invoice_date | 12 | B462, B463, B466 |
| Missing or different extracted vendor_name | 11 | B462, B463, B466 |
| Missing or different extracted currency | 11 | B462, B463, B466 |
| classification (receipt read as other) | 8 | B462, B463, B466 |
| pipeline_failure (ocr_unavailable) | 6 | katana-B180, katana-B181, katana-B182 |

## Browser corpus workflows

Initial browser results

| Fixture or check | Result | Stage | Error / browser log |
| --- | --- | --- | --- |
| B401.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B404.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B405.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B408.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B409.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B412.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B413.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B416.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B417.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| B420.pdf | FAIL | edit | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'Save corrections', exact: true })     - locator resolved to <button disabled>Save corrections</button>   - attempting click action     2 × waiting for element to be visible, enabled and stable       - element is not enabled     - retrying click action     - waiting 20ms |
| Dashboard upload total | PASS | — |  |
| Repeat exact invoice shows warning | FAIL | — | Error: expect(locator).toBeVisible() failed  Locator: getByText(/Duplicate warning/).first() Expected: visible Error: element(s) not found  Call log:   - Expect "toBeVisible" with timeout 55000ms   - waiting for getByText(/Duplicate warning/ |

Latest browser results

| Fixture or check | Result | Stage | Error / browser log |
| --- | --- | --- | --- |
| B401.pdf | PASS | decision |  |
| B404.pdf | PASS | decision |  |
| B405.pdf | PASS | decision |  |
| B408.pdf | PASS | decision |  |
| B409.pdf | PASS | decision |  |
| B412.pdf | PASS | decision |  |
| B413.pdf | PASS | decision |  |
| B416.pdf | PASS | decision |  |
| B417.pdf | PASS | decision |  |
| B420.pdf | PASS | decision |  |
| Dashboard upload total | PASS | — |  |
| Repeat exact invoice shows warning | PASS | — |  |

The initial browser harness tried to save unchanged values. The corrected run changed actual values and verified the decisions and duplicate warning.

Injected total, tax and GSTIN faults flagged: 3/3 (100.0%, 95% Wilson CI 43.9%–100.0%). No automatic approval was observed among the documents that completed into review.

## Bugs and open gaps

| Finding | Severity | Root cause | Fix commit |
| --- | --- | --- | --- |
| Stale organization name after save | Major | The switcher retained membership data from before the save. | fe90ff8 |
| Browser history and document sharing | Major | Workspace and document selection were stored only in UI state. | 420ca6b |
| Upload feedback before failed PDF processing | Major | The toast omitted the pending asynchronous processing state. | 6bc37b8 |

- Several corpus inputs reached the worker but failed OCR. API checkpoints record the actual outcome. A one-cause diagnosis across all inputs remains open.
- Some successful extraction results differ from reference snippets or document labels. The table identifies representative fixture IDs.
- Corrupt and encrypted PDFs were accepted for processing before rejection. Commit 6bc37b8 clarified that processing is pending. The focused Playwright test failed on the previous feedback, then passed with the new toast and the separate terminal failure status.
- The QA worker had neither a Gemini key nor model, so Gemini extraction was unrun. Ticket expiration was measured with a normally issued ticket. Forged tickets and archive bombs were outside the executed tests.
- Automated evidence is limited to the checks and rows above. Complete stakeholder review of every field and full India-specific locale reconciliation remain open.

See [source licenses](CORPUS.md), [human walkthrough](HUMAN_TEST_REPORT.md), and [known issues](../KNOWN_ISSUES.md).

## Final regression

| Command | Observed result |
| --- | --- |
| pytest -q --tb=short -p no:cacheprovider | 357 passed, 2 deprecation warnings in 264.84 s |
| npm run lint | Passed |
| npm run typecheck | Passed |
| npm run test | 50 passed |
| npm run build (isolated frontend image) | Passed, with dependency annotation and bundle size warnings |
| npx playwright test --workers=1 | 7 passed in 1.7 min. The isolated email verification setting was restored after the run. |
| npx playwright test --config playwright.human.config.ts upload-feedback.spec.ts | 1 passed on the strict-verification stack after failing on the previous toast. |
