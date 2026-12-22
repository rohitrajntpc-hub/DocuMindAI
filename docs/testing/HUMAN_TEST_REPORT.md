# Human-style browser exploratory report

Headed Chromium ran at 1280×800 with a 400 ms slowMo setting on a fresh isolated Compose project. Account creation and verification used the application and MailHog web UI. Browser screenshots were inspected in groups and on individual screens where needed. The API corpus was active during part of the walkthrough, so it added rows to the list. The table preserves what the initial run observed. The follow-up used targeted regression checks and distinct browser contexts.

| Scenario | Recorded steps | Result | Scope and open checks |
| --- | --- | --- | --- |
| 01-new-user | 10 | PASS for recorded checks | Signup, verification, settings, enrolled roles. Actual invitation delivery remains unverified. |
| 02-accountant | 3 | PASS for recorded checks | File chooser, review correction and browser DataTransfer. Operating-system drag gesture unrun. |
| 03-mistakes | 6 | FAIL for recorded checks | Type and size errors, asynchronous corrupt and encrypted PDF checks, and Back. Rapid repeated submission, mid-upload refresh and tab closure, long or unusual form values and same-file alias workflow unrun here. |
| 04-finance | 1 | PASS for recorded checks | Reasonless rejection blocked and one approval. Full high-risk review, reasoned rejection sequence, and count reconciliation unrun here. |
| 05-viewer | 1 | FAIL for recorded checks | Navigation inspected. Initial run missed a document displaced by the corpus. Focused test uses the search box. |
| 06-tenant | 1 | FAIL for recorded checks | Initial UI had no copyable route. Focused link test and API check run separately. |
| 07-two-tabs | 1 | FAIL for recorded checks | Opening the second tab reproduced the missing route. Two-tab stale edits unrun. The separate API race recorded competing results. |
| 08-keyboard | 1 | PASS for recorded checks | Tab focus and skip link. Full keyboard-only upload-to-approval unrun. |
| 09-mobile | 2 | PASS for recorded checks | 390x844 and 768x1024 views inspected. Full mobile approval workflow unrun. |
| 10-network | 1 | PASS for recorded checks | Offline attempt and online retry. Mid-transfer disconnection and slow-3G timing unrun. |
| 11-preferences | 1 | PASS for recorded checks | Theme and saved threshold after reload. |
| 12-reports | 1 | PASS for recorded checks | CSV/PDF downloaded and recognized, Audit Log visible. Full report and dashboard reconciliation and IST requirements unrun. |
| 13-session | 1 | PASS for recorded checks | Logout and Back. Genuine 15-minute idle expiry unrun. |

## Step results

| Scenario | Step | Expected | Actual | Status | Screenshot | Browser errors/requests |
| --- | --- | --- | --- | --- | --- | --- |
| 01-new-user | malformed-email | Invalid email and weak password have understandable validation | Browser blocked both inputs. | PASS | [PNG](human/01-new-user/01-malformed-email.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | verify-email | Signup email arrives and a visible MailHog link verifies account | Observed expected UI | PASS | [PNG](human/01-new-user/02-verify-email.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | organize | Verified admin logs in and can name the workspace in Settings | Observed expected UI | PASS | [PNG](human/01-new-user/03-organize.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | create-accountant | New role holder can register and verify using MailHog UI | Observed expected UI | PASS | [PNG](human/01-new-user/04-create-accountant.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | assign-accountant | Admin can assign a role to a previously verified account | Role assigned after the other person created and verified an account. | PASS | [PNG](human/01-new-user/05-assign-accountant.png) | None recorded |
| 01-new-user | create-viewer | New role holder can register and verify using MailHog UI | Observed expected UI | PASS | [PNG](human/01-new-user/06-create-viewer.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | assign-viewer | Admin can assign a role to a previously verified account | Role assigned after the other person created and verified an account. | PASS | [PNG](human/01-new-user/07-assign-viewer.png) | None recorded |
| 01-new-user | create-finance | New role holder can register and verify using MailHog UI | Observed expected UI | PASS | [PNG](human/01-new-user/08-create-finance.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 01-new-user | assign-finance | Admin can assign a role to a previously verified account | Role assigned after the other person created and verified an account. | PASS | [PNG](human/01-new-user/09-assign-finance.png) | None recorded |
| 01-new-user | create-foreign | New role holder can register and verify using MailHog UI | Observed expected UI | PASS | [PNG](human/01-new-user/10-create-foreign.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 02-accountant | first-upload | Accountant can switch workspace and upload through the file chooser | Upload reached review in 15.5 seconds; progress visibility during transfer was not measured. | PASS | [PNG](human/02-accountant/01-first-upload.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 02-accountant | review-correction | Review exposes evidence and an edited amount can be corrected before submitting | Observed expected UI | PASS | [PNG](human/02-accountant/02-review-correction.png) | None recorded |
| 02-accountant | drop-upload | Dropping a local PDF highlights the drop area and uploads it | Browser DataTransfer drag/drop dispatched against the actual drop area. | PASS | [PNG](human/02-accountant/03-drop-upload.png) | None recorded |
| 03-mistakes | file-plain | Invalid file gives clear type feedback | Observed expected UI | PASS | [PNG](human/03-mistakes/01-file-plain.png) | None recorded |
| 03-mistakes | file-invalid-type | Invalid file gives clear type feedback | Observed expected UI | PASS | [PNG](human/03-mistakes/02-file-invalid-type.png) | 415 POST /api/organizations/<id>/documents<br>console Failed to load resource: the server responded with a status of 415 (Unsupported Media Type) |
| 03-mistakes | file-oversize | Invalid file gives clear size feedback | Observed expected UI | PASS | [PNG](human/03-mistakes/03-file-oversize.png) | None recorded |
| 03-mistakes | file-corrupt | Invalid file gives clear processing feedback | Observed expected UI | PASS | [PNG](human/03-mistakes/04-file-corrupt.png) | None recorded |
| 03-mistakes | file-locked | Invalid file gives clear processing feedback | Observed expected UI | PASS | [PNG](human/03-mistakes/05-file-locked.png) | None recorded |
| 03-mistakes | history-navigation | Browser Back restores the preceding workspace page | Error: expect(locator).toBeVisible() failed  Locator: getByRole('heading', { name: 'Documents', exact: true }) Expected: visible Timeout: 4000ms Error: element(s) not found  Call log:   - Expect "toBeVisible" with timeout 4000ms | FAIL | [PNG](human/03-mistakes/06-history-navigation.png) | None recorded |
| 04-finance | review-decisions | Finance can open the queue, sees rejection blocked without a reason, and can approve | Observed expected UI | PASS | [PNG](human/04-finance/01-review-decisions.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized)<br>requestfailed GET /api/organizations/<id>/analytics net::ERR_ABORTED<br>requestfailed GET /api/organizations/<id>/documents net::ERR_ABORTED |
| 05-viewer | permissions | Viewer can browse and lacks upload, approval and delete actions | TimeoutError: locator.click: Timeout 9000ms exceeded. Call log:   - waiting for getByRole('button', { name: 'B401.pdf', exact: true }).first()  | FAIL | [PNG](human/05-viewer/01-permissions.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 06-tenant | copy-document-location | Another tenant entering the copied document URL gets a clear access message | Error: Opening a document left the address at the app root. The UI provides no document deep link to copy. | FAIL | [PNG](human/06-tenant/01-copy-document-location.png) | 401 POST /api/auth/refresh<br>console Failed to load resource: the server responded with a status of 401 (Unauthorized) |
| 07-two-tabs | open-same-document-two-tabs | A reviewer can open an already selected document in a second tab | Error: expect(locator).toBeVisible() failed  Locator: getByRole('heading', { name: 'B401.pdf', exact: true }) Expected: visible Timeout: 5000ms Error: element(s) not found  Call log:   - Expect "toBeVisible" with timeout 5000ms | FAIL | [PNG](human/07-two-tabs/01-open-same-document-two-tabs.png) | None recorded |
| 08-keyboard | tab-focus | Keyboard Tab reaches the skip link with visible focus | Observed expected UI | PASS | [PNG](human/08-keyboard/01-tab-focus.png) | None recorded |
| 09-mobile | viewport-390 | Mobile navigation and document list fit within viewport | Observed expected UI | PASS | [PNG](human/09-mobile/01-viewport-390.png) | None recorded |
| 09-mobile | viewport-768 | Mobile navigation and document list fit within viewport | Observed expected UI | PASS | [PNG](human/09-mobile/02-viewport-768.png) | None recorded |
| 10-network | offline-upload | Offline upload shows a readable error and retry works online | Observed expected UI | PASS | [PNG](human/10-network/01-offline-upload.png) | requestfailed POST /api/organizations/<id>/documents net::ERR_INTERNET_DISCONNECTED<br>console Failed to load resource: net::ERR_INTERNET_DISCONNECTED |
| 11-preferences | theme-and-saved-setting | Dark theme and threshold persist across reload | Observed expected UI | PASS | [PNG](human/11-preferences/01-theme-and-saved-setting.png) | requestfailed GET /api/organizations/<id>/settings net::ERR_ABORTED<br>requestfailed GET /api/organizations/<id>/members net::ERR_ABORTED |
| 12-reports | report-downloads | CSV and PDF download via the Settings UI | Both artifacts downloaded and validated at the format level. Audit table visible. | PASS | [PNG](human/12-reports/01-report-downloads.png) | None recorded |
| 13-session | logout-back | Back after logout does not display the authenticated dashboard | Observed expected UI | PASS | [PNG](human/13-session/01-logout-back.png) | None recorded |

## Bug outcomes

| ID | Severity | Reproduction | Expected | Initial observation | Evidence | Fix |
| --- | --- | --- | --- | --- | --- | --- |
| H01 | Major | Save a new organization name in Settings. | Switcher updates after the server accepts the save. | Settings showed Saved, switcher showed the previous name. | [PNG](human/01-new-user/03-organize.png) | fe90ff8 |
| H02 | Major | Click Documents, click Analytics, then use browser Back. Open a document and copy the address. | Browser restores the page and authorized reviewers can share and reopen a document. | Back left the workspace. Selecting a document left the address at the app root. | [Back PNG](human/03-mistakes/06-history-navigation.png), [two-tabs PNG](human/07-two-tabs/01-open-same-document-two-tabs.png) | 420ca6b |
| H03 | Major | Upload a corrupt or encrypted PDF. | Feedback should distinguish accepting a file from successfully processing it. | An upload-success toast appeared before the later processing failure. | [PNG](human/03-mistakes/04-file-corrupt.png) | 6bc37b8 |
| H04 | UX note | Add a new member who has never used the app. | The workflow explains account creation and verification. | The form assigns a role to an existing verified account. The person needs to complete signup separately. | [PNG](human/01-new-user/05-assign-accountant.png) | Open |

The independent Playwright regression rerun confirmed the rename, Back and Forward, viewer access via a reopened document link, and a clear denial when another workspace tried that link. The original viewer step timed out because the fixture was paginated out of the first page during concurrent corpus activity. The corrected test located it through visible search. The focused corrupt-PDF regression reproduced the ambiguous upload toast and passed after the fix. The earlier full run after the settings and navigation fixes recorded 357 backend, 50 Vitest and 7 existing Playwright tests passing.

## Five first-day frustrations

1. The switcher showed the old name after Settings confirmed the rename.
2. Browser Back could leave the workspace and display a consumed verification screen.
3. Document detail had no shareable address, so a second reviewer opened the dashboard.
4. Corrupt or encrypted files initially showed an upload-success toast, followed by a failed processing outcome.
5. The Members form requires the recipient to create and verify an account before a role can be assigned. The visible control is a membership editor.

The mobile screenshots showed stacked upload controls and narrow lists. The two viewport checks found no page-wide horizontal scrolling. The keyboard screenshot verified the skip-link destination. It did not verify keyboard operation for every control.

Expected logged-out refresh requests returned 401 and produced Chromium console messages. These observations are preserved above with failed requests and HTTP errors.

## Additional browser checks

| Step | Expected | Actual | Result | Screenshot | Browser issues |
| --- | --- | --- | --- | --- | --- |
| empty-file | A zero-byte PDF shows a size error | Empty PDF blocked by the visible chooser workflow. | PASS | [PNG](human/follow-up/empty-file.png) | None |
| refresh-during-upload | Leaving mid-transfer preserves the session and offers another upload | Slow 3G transfer showed progress before interruption. No matching completed upload was visible after reopening. | PASS | [PNG](human/follow-up/refresh-during-upload.png) | POST /api/organizations/ede1c1d1-3fea-4b4a-86c4-b4cb4503d7af/documents net::ERR_ABORTED |
| close-during-upload | Leaving mid-transfer preserves the session and offers another upload | Slow 3G transfer showed progress before interruption. No matching completed upload was visible after reopening. | PASS | [PNG](human/follow-up/close-during-upload.png) | None |
| simulated-idle | Browser timer refresh preserves the workspace after simulated idle | Fifteen browser-clock minutes triggered a successful refresh. Server-side token expiry was not advanced. | PASS | [PNG](human/follow-up/simulated-idle.png) | GET /api/organizations/ede1c1d1-3fea-4b4a-86c4-b4cb4503d7af/analytics net::ERR_ABORTED<br>GET /api/organizations/ede1c1d1-3fea-4b4a-86c4-b4cb4503d7af/documents net::ERR_ABORTED |
| five-confirm-clicks | Rapid repeat clicks record one confirmation | Five browser mouse clicks yielded one confirmation entry. | PASS | [PNG](human/follow-up/five-confirm-clicks.png) | None |
| same-bytes-different-name | Renaming a file still results in a duplicate warning | The Review panel reported identical content for the differently named file. | PASS | [PNG](human/follow-up/same-bytes-different-name.png) | None |

The initial rapid-click locator also matched text outside Review history. The rerun counted only history list entries and observed one confirmation after five clicks.

Downloaded report content check: the CSV contains 38 data rows and the PDF spans two pages. Both contain B401.pdf. The concurrent API activity prevented a same-instant reconciliation with the dashboard.
