# DocuMind AI

DocuMind AI is a document processing application under development. The foundation includes React, FastAPI, PostgreSQL, Redis, local email capture, and Alembic migrations. See docs/DEFERRED.md for milestone status.

## Windows development

From the project directory in PowerShell, create local credentials once:

```powershell
Copy-Item .env.example .env
$secret = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
(Get-Content .env) -replace '^POSTGRES_PASSWORD=$', "POSTGRES_PASSWORD=$secret" | Set-Content .env
docker compose up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8000/health
```

Open http://127.0.0.1:5173 for the web app, http://127.0.0.1:8000/docs for API documentation, and http://127.0.0.1:8025 for MailHog.

```powershell
docker compose run --rm backend ruff check .
docker compose run --rm backend mypy app
docker compose run --rm backend pytest
docker compose build frontend
```

For host development with Python 3.12 and Node 20, start PostgreSQL (host port 55432), Redis and MailHog with `docker compose up -d db redis mailhog`. From the repository root, create the backend virtual environment using the Python 3.12 interpreter (`python -m venv backend/.venv` when Python 3.12 is on PATH). From backend, install via `./.venv/Scripts/python.exe -m pip install -r requirements.txt`, run `./.venv/Scripts/python.exe -m alembic upgrade head`, then run `./.venv/Scripts/python.exe -m uvicorn app.main:app --reload`. In a separate PowerShell session from frontend, run `npm ci` and `npm run dev`.

## Foundation verification

The Python 3.12 and Node 20 images built successfully. Standard Compose startup returned HTTP 200 from the API, the frontend health proxy, and MailHog. Ruff and mypy passed in the backend container, and the foundation test suite passed (1 test).
