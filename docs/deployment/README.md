# Deployment

For local Windows development, follow the project README. The production override keeps PostgreSQL, Redis, and FastAPI off published host ports. MailHog is disabled unless the local email profile is explicitly enabled.

## Configure the production environment

Use a private host and an HTTPS reverse proxy pointing to the frontend port on loopback. Set a unique database password, a random JWT secret of at least 32 bytes, the production PUBLIC_WEB_URL, an explicit CORS_ORIGINS list, and SMTP_HOST, SMTP_PORT, SMTP_USERNAME and SMTP_PASSWORD for an authenticated STARTTLS relay. Keep production environment files outside source control. The override forces secure refresh cookies. Deploy the API and reverse proxy on a trusted private container network because forwarded client addresses are accepted from that network.

```powershell
docker compose -f docker-compose.yml -f docker-compose.prod.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.prod.yml build
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --no-build --wait
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

Persist and back up PostgreSQL and document storage together. Validate database and file restores on a separate host. Keep one scheduler per stack. Use multiple workers for throughput after profiling with representative documents. Configure ClamAV before accepting untrusted documents from external users.

## Migrations

Back up the database before upgrades. Verify the current revision and run the migration in the deployment environment before making the release available. Local Compose runs migrations and API role provisioning in the one-shot migrate service before starting the backend.

```powershell
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic upgrade head
docker compose run --rm migrate alembic current
```

Deploy a single migration runner during upgrades of a replicated environment. Review destructive operations and restore plans before a downgrade.

## Checkout verification

Run the normal Compose stack, then verify the backend inside Linux containers and the browser from PowerShell. Browser tests create test accounts and documents, so point them at a dedicated QA deployment.

```powershell
docker compose exec -T backend ruff check .
docker compose exec -T backend mypy app
docker compose exec -T worker coverage run --source app --branch -m pytest -q
docker compose exec -T worker coverage report
Set-Location frontend
npm ci
npm run lint
npm test
npx playwright install chromium
npm run e2e
```

## Operational limits

The packaged storage backend is filesystem-based. Keep the API and worker on a shared filesystem when deploying them separately. Repository queries enforce organization scope, but RLS policies independently scope core operational tables for the non-owner API role. Set BACKEND_POSTGRES_USER and BACKEND_POSTGRES_PASSWORD to that role and use the database owner only for migrations and trusted background processing. Keep those credentials separate. Live Gemini integration, production load testing, and disaster recovery require verification in the deployment environment.

### PostgreSQL runtime permissions

Provision an unprivileged backend login that owns no tables, has no BYPASSRLS privilege, and cannot create objects in the application schema. Grant CONNECT on the database, USAGE on the schema, and the table operations the API uses. Run all migrations with the database owner before starting the production backend. Set POSTGRES_USER and POSTGRES_PASSWORD to the migration credentials in the PowerShell environment before running the migration command below. Passing variable names without values avoids writing passwords into shell history.

```powershell
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm --no-deps -e POSTGRES_USER -e POSTGRES_PASSWORD backend alembic upgrade head
```

The local API connects with its dedicated login. The bootstrap and current background worker use the PostgreSQL owner. Keep those services isolated from user-facing network access.
