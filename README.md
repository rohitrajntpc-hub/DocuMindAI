# DocuMind AI

DocuMind AI is a document processing application under development. The foundation includes React, FastAPI, PostgreSQL, Redis, local email capture, and Alembic migrations. See [completion status](docs/COMPLETION_STATUS.md) for audited milestone coverage and [deferred scope](docs/DEFERRED.md) for remaining work.

**Not a substitute for accounting audit.** Keep financial sign-off with authorized reviewers.

## Windows development

From the project directory in PowerShell, create local credentials once:

```powershell
Copy-Item .env.example .env
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
$databaseBytes = New-Object byte[] 32
$apiBytes = New-Object byte[] 32
$jwtBytes = New-Object byte[] 48
try {
    $random.GetBytes($databaseBytes)
    $random.GetBytes($apiBytes)
    $random.GetBytes($jwtBytes)
} finally {
    $random.Dispose()
}
$databasePassword = [Convert]::ToBase64String($databaseBytes)
$apiPassword = [Convert]::ToBase64String($apiBytes)
$jwtSecret = [Convert]::ToBase64String($jwtBytes)
(Get-Content .env) -replace '^POSTGRES_PASSWORD=$', "POSTGRES_PASSWORD=$databasePassword" -replace '^BACKEND_POSTGRES_PASSWORD=$', "BACKEND_POSTGRES_PASSWORD=$apiPassword" -replace '^JWT_SECRET=$', "JWT_SECRET=$jwtSecret" | Set-Content .env
docker compose up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8000/health
```

Open http://127.0.0.1:5173 for the web app, http://127.0.0.1:8000/docs for API documentation, and http://127.0.0.1:8025 for MailHog.

When a second local stack publishes a different web port, set `PUBLIC_WEB_URL` and `CORS_ORIGINS` in that clone’s .env to its browser origin, then run `docker compose up -d --wait` to apply the settings. Set `DOCUMIND_WEB_URL` and `DOCUMIND_MAIL_URL` when running Playwright against the alternate ports.

```powershell
docker compose run --rm backend ruff check .
docker compose run --rm backend mypy app
docker compose exec -T worker pytest
docker compose build frontend
```

For host development with Python 3.12 and Node 24, start PostgreSQL (host port 55432), Redis and MailHog with `docker compose up -d db redis mailhog`. From the repository root, create the backend virtual environment using the Python 3.12 interpreter (`python -m venv backend/.venv` when Python 3.12 is on PATH). From backend, install via `./.venv/Scripts/python.exe -m pip install -r requirements.txt -r requirements-auth.txt -r requirements-extraction.txt python-multipart==0.0.33`, run `./.venv/Scripts/python.exe -m alembic upgrade head`, then run `./.venv/Scripts/python.exe -m uvicorn app.main:app --reload`. In a separate PowerShell session from frontend, run `npm ci` and `npm run dev`.

### Upgrade an existing local stack

Add a new `BACKEND_POSTGRES_PASSWORD` to the existing `.env` using the same random generation above. Keep `POSTGRES_PASSWORD` as the credential for the existing database volume. Set `BACKEND_POSTGRES_USER` to a dedicated login or use the default `documind_api`. Run `docker compose up -d --wait` with the existing images. The migration service provisions the API role before startup. The worker runs integration tests because their fixtures create PostgreSQL schemas.

For a host-run API, run migrations with the owner first. Set the API process's POSTGRES_USER and POSTGRES_PASSWORD to the restricted login in its own PowerShell session.

The workspace opens to an API-backed dashboard with recent documents, approvals, and risk. Use the top bar to switch organizations or select light, dark, or system appearance. Responsive dashboard previews are in [docs/screenshots](docs/screenshots/).

## Foundation verification

The Python 3.12 and Node 24 images built successfully. Standard Compose startup returned HTTP 200 from the API, the frontend health proxy, and MailHog. Ruff and mypy passed in the backend container, and the foundation test suite passed (1 test).

## Authentication and organizations

Register with an email and a password of at least 12 characters. Local Docker Compose signs you in immediately and creates a My workspace organization. Set AUTH_REQUIRE_EMAIL_VERIFICATION=true for local email verification through MailHog. Production Compose requires email verification. Password reset is available from the sign-in page. Registering creates an organization with an initial organization administrator. Administrators can add verified accounts and assign roles through the organization membership API. Access tokens expire after 10 minutes and refresh cookies rotate on use. Keep COOKIE_SECURE enabled with HTTPS outside local development.

The four organization roles are organization administrator, finance manager, accountant, and viewer. Global Super Admin is provisioned through trusted database administration after verifying the account. It is unavailable in the public registration and membership forms.

Run the targeted tests first and then the full suite with branch coverage.

```powershell
docker compose exec -T worker pytest tests/auth -x -q
docker compose exec -T worker coverage run --source app --branch -m pytest -q
docker compose exec -T worker coverage report
```

Integration tests create and remove their own PostgreSQL schemas and exercise the running Redis instance. For local browser checks, MailHog receives verification and password reset email without delivering to external recipients.

## Documents

Choose an organization and upload a PDF, PNG, or JPEG up to 25 MiB. The workspace supports search, version history, preview, download, and soft deletion. Downloads use a 60-second signed ticket bound to the authenticated user and file version. Compose stores files in its named document-files volume.

Set CLAMAV_HOST and CLAMAV_PORT to enable scanning through a reachable ClamAV daemon. When enabled, an unavailable scanner blocks the upload. The local default leaves scanning disabled.

M2 verification on the Python 3.12 container passed Ruff, mypy, and the 13-test full suite at 91% combined statement and branch coverage.

## Extraction worker

Compose starts a Celery worker and scheduler alongside PostgreSQL and Redis. A successful upload queues a database-backed job. PyMuPDF reads digital PDFs and the worker falls back to local Tesseract OCR for scanned pages and images. The document workspace shows progress and extracted fields with page evidence. Extraction places documents in human review.

The local rule-based provider is the default. It preserves row evidence for clearly labeled four-column invoice tables. The worker checks invoices with a PO reference against tenant purchasing and receipt data, and stores discrepancies as review warnings. The worker saves a deterministic low, medium, or high risk assessment after duplicate and PO checks. Approval always requires an explicit human action. Invoices processed before risk scoring was introduced remain unassessed until recalculated by editing or reprocessing. To enable Gemini, configure GEMINI_API_KEY and GEMINI_MODEL and then explicitly enable external AI in that organization through the data-policy API. Before sending text, the worker removes email addresses and recognized account-number lines. It verifies evidence against the original local text and falls back to local extraction if the provider fails. [Gemini structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output)

```powershell
docker compose exec -T worker pytest tests/extraction -x -q
docker compose exec -T worker tesseract --version
docker compose exec -T worker celery -A app.extraction.celery_app:celery inspect ping
```

M3 verification passed six extraction checks in the Tesseract worker and 19 tests in the full worker suite at 82% combined statement and branch coverage. Celery connected to Redis and replied to the readiness check.

Invoice validation records reasons for arithmetic, date, tax, currency, and GSTIN findings. Duplicate checks compare content and normalized invoice facts within the organization. The GSTIN check digit is checked locally and vendor registration still requires verification. [GSTIN check-digit method](https://gstinapi.in/blog/gstin-format-explained)

Reviewers can compare fields with source evidence, save corrections, and confirm the review. An authorized approver can then approve or reject with a reason. The approval queue filters confirmed documents. Changes and decisions remain in the review history.

## Analytics and demo documents

The Analytics tab uses PostgreSQL records for status totals, monthly activity, duplicate warnings, invoice value by currency, and mean processing time. Organization administrators can filter audit entries by action.

The samples folder contains a synthetic invoice PDF, a rendered PNG, and a degraded scan. Generate new fixtures without changing tenant data using the explicit demo command. Optionally add --seed-email with an existing verified account to create an isolated demo organization for that account.

```powershell
docker compose exec -T backend python -m scripts.seed_demo --demo --fixtures /tmp/documind-fixtures
```

## Purchasing

Organization administrators and finance managers can add vendors, create purchase orders, and record goods receipts. Receipt CSV imports require item_id, reference, received_on, and quantity. The CSV file limit is 128 KB. The API bounds the multipart body before parsing and allows room for multipart headers. The purchase-order API returns up to 50 orders per page. Open a document and run the match to compare its extracted or reviewed fields against the order and received quantities.


## Approval Center and invoices

Organization administrators can enable an invoice approval threshold with a currency. At or below that amount an Accountant submits the invoice for human approval. Above it a Finance Manager must approve. Missing amounts and different currencies also require a Finance Manager. The Approval Center lists confirmed documents and opens the existing review controls for authorized approvers. The Invoices view shows paginated, tenant-scoped records from active document versions and opens the source document for review. Migration 0010 backfills normalized fields and Decimal line items from existing extraction and review data.
## Reports and settings

The Settings view includes CSV and PDF exports, organization membership, invoice date locale, external AI consent, and personal notification preferences. Approval and rejection create in-app notifications. Email alerts are opt-in.

## Release verification

Run from the clone you want to verify, after creating and populating its local .env as above.

~~~powershell
docker compose up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
docker compose run --rm --no-deps --entrypoint alembic migrate current
docker compose exec -T backend ruff check .
docker compose exec -T backend mypy app
docker compose exec -T worker pytest --cov=app --cov-branch
Push-Location frontend
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
npx playwright install chromium
npx playwright test
Pop-Location
~~~

The migration service uses the migration database role. The API role has restricted privileges, including denial of direct access to Alembic metadata. The latest observed results and release verdict are in the [release checklist](docs/RELEASE_CHECKLIST.md). See [known limitations](docs/KNOWN_LIMITATIONS.md) for OCR and external-provider constraints.
