# FounderHub MVP

FounderHub includes private founder workspaces, public startup discovery, member profiles, follows, updates, community feedback, experiment discussions, idea voting, and connection requests, as well as AI validation, roadmaps, document guides, and OCR.

## Project structure
- `backend/` — API, database migrations, and backend tests
- `client/founderhub/` — React frontend
- `mock-data/` — seed data for local development
- `backups/` — original ZIP archive

The public website is available at `/`, `/domains`, and `/domains/<domain-id>`. Public visitors can browse domain previews without an account. Starting validation routes through the existing login/register page and preserves the chosen domain and validation track before opening `/app`. The static hosting configuration rewrites direct public-route requests to the React entry point.

## Local setup (Windows)

1. Create a PostgreSQL database, then copy `backend/.env.example` to `backend/.env`. Set `DATABASE_URL` to that database. The listed CORS origins support Vite on its default port and its common fallback port, using either `localhost` or `127.0.0.1`; if Vite uses another port, add the exact frontend origin to `CORS_ORIGINS`.
2. Generate a unique signing key:

```powershell
cd backend
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `SECRET_KEY` in `backend/.env`. Keep this file private and never commit it. The API requires a signing key of at least 32 characters.

3. Install pinned dependencies and migrate the database:

```bat
cd backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m app.migrate
cd ..
psql -U postgres -d Founderhub -f mock-data\seed_data.sql
```

The `psql` database must match `DATABASE_URL` (database names can be case-sensitive). Migrations run in order and are recorded in `schema_migrations`. Add future changes as new numbered SQL files under `backend/migrations`. Existing startups whose former owner cannot be mapped to a user remain private and unowned; review and assign such legacy rows before launch.

4. Install and start the frontend:

```bat
cd client\founderhub
npm ci

```

Start the backend from a second terminal:

```bat
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

You can also use `Start-FounderHub.bat` after configuring the database, secret, and migrations.

## Accounts and community

By default, anyone can register with email and a password of at least 12 characters. Accounts start as community members and become founders when they create a startup. Startup workspaces, roadmaps, OCR uploads, and AI history are owner-scoped. New startups and experiments are private by default; founders can opt in to public discovery and community feedback. Existing pre-P3 startups and experiments migrate as private to avoid publishing old data unexpectedly. Public profiles never expose email addresses.

For a small private pilot, set `PILOT_INVITE_ONLY=true` and a private `PILOT_INVITE_CODE` in `backend/.env`, then restart the API. Generate a code with:

```bat
cd backend
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"
```

Share the code only with your invited testers. It is a reusable group code, not a one-time invitation; rotate it in `backend/.env` if it is shared too widely. Existing accounts can still sign in. Leave `PILOT_INVITE_ONLY=false` for open local development.

Members can discover and follow public startups, add questions/ideas/suggestions, vote on ideas and suggestions, leave comments on posts and shared experiments, and send/accept connection requests. Use the Community section to edit a profile and find members.

## Configuration and deployment

For Neon, set `DATABASE_URL` to its pooled connection string for normal API requests and `DATABASE_URL_UNPOOLED` to the direct connection string for schema migrations. The app keeps using SQLAlchemy with PostgreSQL; Neon-specific query code is not needed. For AI analysis, set `GROQ_API_KEY` for live analysis or explicitly set `AI_DEMO_MODE=true` for the demo response. OCR accepts images up to 10 MB and requires Tesseract on the backend machine.

Live AI calls are protected by shared pilot limits stored in the existing PostgreSQL rate-limit table: by default, each account can make 3 requests per 24 hours, all accounts together can make 40 requests per 24 hours, and the service accepts at most 2 requests per minute. Configure these with `AI_DAILY_USER_LIMIT`, `AI_DAILY_GLOBAL_LIMIT`, and `AI_GLOBAL_PER_MINUTE_LIMIT`. Each generation is capped at 800 completion tokens via `AI_MAX_COMPLETION_TOKENS`. Failed provider attempts count toward the request caps; demo-mode analyses do not use the live-AI quota. These are request limits, not a provider billing meter.

Password recovery requires SMTP settings in `backend/.env`: `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_EMAIL`, and, when required by the mail provider, `SMTP_USERNAME` and `SMTP_PASSWORD`. Port 587 uses STARTTLS; set `SMTP_USE_SSL=true` for an SSL SMTP endpoint such as port 465. Set `FRONTEND_URL` to the app's public address. Reset links expire after 30 minutes and are single-use. The reset endpoint returns a setup message if SMTP is not configured.

## Domain-specific validation

FounderBase includes a configurable Innovation Domain and Validation Track foundation:

- 11 innovation domains are registered in the backend and database.
- The `Innovation Track` evaluates technical novelty, feasibility, research, prototype potential and impact.
- The `Startup Track` evaluates the customer problem, demand, competition, business model and growth potential.
- AI analyses receive the selected domain, track, domain-specific questions and track evaluation criteria.
- Existing idea-analysis requests remain backward compatible: they default to Open Innovations and the Startup Track.
- Domain and track selections are stored with startup profiles and AI analysis history.

Run migration `006_domain_validation_foundation.sql` before using the new fields. The registry is in `backend/app/domain_registry.py`; the migration also stores the registries in PostgreSQL for configurable future expansion.

## Evidence traceability

FounderBase stores evidence as owner-scoped records with a source, evidence type, supporting/contradictory/missing classification, retrieval metadata and verification status. Patent reports also add their retrieved public patent records to the evidence repository. Use `/api/evidence/records` to list or add evidence and `/api/evidence/summary?startup_id=<id>` for a plain-language evidence summary.

## Patent Intelligence

uvicorn app.main:app --reloadPatent Intelligence searches the public `patents-public-data.patents.publications` BigQuery table and saves owner-scoped reports in PostgreSQL. The backend checks the live table schema before running its parameterized search; each query has a hard `maximum_bytes_billed` limit of 300 GB.

To avoid monetary charges, use a Google BigQuery Sandbox project that has **no billing account attached**. The [BigQuery Sandbox documentation](https://cloud.google.com/bigquery/docs/sandbox) says it can be used without a credit card or billing account. The public table is not partitioned or clustered; a dry run estimated about 237 GB for a full search. A search can therefore consume about 24% of BigQuery's 1 TB monthly free query quota. Do not enable billing or increase the per-query limit beyond 300 GB. Configure Google Application Default Credentials for that project, then set these values in `backend/.env`:

```dotenv
BIGQUERY_PROJECT_ID=your-sandbox-project-id
BIGQUERY_LOCATION=US
BIGQUERY_SANDBOX_CONFIRMED=true
BIGQUERY_MAX_BYTES_BILLED=300000000000
```

For local development, authenticate with the Google Cloud CLI using `gcloud auth application-default login`. The app does not store Google credentials. Search can fail when the sandbox query limit is reached; narrow the query rather than raising the cap. `BIGQUERY_SANDBOX_CONFIRMED=true` is an explicit operator confirmation and does not itself verify the project's billing state.

Evidence-based AI analysis reuses the configured Groq integration, but is off by default for patent reports. Set `PATENT_AI_ENABLED=true` only after confirming your existing Groq account is using free-tier access. It also requires `GROQ_API_KEY` and `AI_DEMO_MODE=false`. With analysis disabled, patent records are still searchable and saved; the report explains why AI guidance was not generated. No patent demo records or fallback AI conclusions are used.

For deployment, use HTTPS behind a trusted reverse proxy, set `CORS_ORIGINS` to the exact frontend origin(s), use a dedicated database and a strong unique `SECRET_KEY`, and configure proxy-header trust only for known proxy addresses. Do not expose the development server or PostgreSQL port publicly. Access tokens expire after 30 minutes and are held in browser session storage.

Before opening registration to the public internet, configure and verify SMTP password recovery, add email verification, and establish user-content reporting/moderation procedures. Authentication rate limits are stored in PostgreSQL and shared across API workers; configure trusted proxy forwarding so they use the actual client IP.

## Tests

Run unit tests from `backend`:

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
```

PostgreSQL API integration tests are skipped unless `TEST_DATABASE_URL` points to a dedicated database whose name contains `test`. They apply migrations and create/delete only test-prefixed accounts. Never point `TEST_DATABASE_URL` at a production or personal database.
