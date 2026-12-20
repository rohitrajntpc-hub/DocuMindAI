# DocuMind AI contributor guide

Use PowerShell from the repository root. Copy .env.example to .env and populate local secrets. Use Docker Compose for Python 3.12 and Node 20 and keep all database migrations in backend/migrations.

- Run `docker compose config --quiet` to validate the Compose file.
- Run `docker compose run --rm backend pytest` and `docker compose run --rm backend ruff check .`.
- Run `docker compose run --rm backend mypy app`.
- Run `docker compose build frontend` to type-check and build the web app.
- Run `docker compose run --rm backend alembic upgrade head` to apply migrations.

Keep request handling, service logic, and repository queries in separate modules. Tenant queries must explicitly carry the organization ID. Represent monetary amounts using Decimal and PostgreSQL NUMERIC(18,2). Add independent tests for tenant boundaries and approval permissions. Keep secrets and document contents out of logs and Git. Update the README and record unfinished requirements in docs/DEFERRED.md before closing each milestone.
