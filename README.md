# HackEval AI

HackEval AI is an explainable, role-aware hackathon management and intelligent project-evaluation MVP. It is designed as a college major-project foundation: polished enough to demonstrate, modular enough to extend, and explicit about the boundaries of automated risk scoring.

## What is included

- Responsive organizer workspace with Overview, Hackathons, Submissions, Leaderboard, Analytics, and Settings screens.
- FastAPI REST service with JWT login/register, role checks, hackathon/team/submission flows, judge evaluation, audit events, live leaderboard data, and OpenAPI docs.
- Four role-specific authentication portals with server-verified permissions, HTTP-only access/refresh cookies, session rotation, password recovery, account administration, and audit history.
- Repository analysis, static-code-analysis, scoring, and fraud-risk service abstractions that return explainable output.
- Safe sandbox adapter: untrusted code is **never** run by the API process. It responds only through a separately configured isolated runner.
- Deterministic demo fallback for AI evaluation, explicitly returned as `model_mode: "demo_fallback"`. This can be swapped for an LLM service without changing the API callers.

## Project structure

```text
frontend/          React + TypeScript + Vite interface
backend/app/       FastAPI routers, schemas, security, and services
backend/tests/     Unit tests for core evaluation services
docker-compose.yml PostgreSQL service for production-style local setup
```

## Run locally

Prerequisites: Node.js 20+, Python 3.11+, and optionally Docker Desktop.

For the complete local stack (PostgreSQL, Redis, API, sandbox runner, and
frontend), use Docker Compose:

```powershell
Copy-Item backend\.env.example backend\.env
# Set PORTAL_ACCESS_PASSWORD in backend\.env before starting the stack.
docker compose up --build
```

Open `http://localhost:5173`; the API is available at `http://localhost:8000`
and its docs at `http://localhost:8000/docs`. The backend container applies the
Alembic migration automatically on startup. Stop the stack with:

```powershell
docker compose down
```

### Deploying the API with Render

The repository root includes a Dockerfile for the API, so a Render Docker
service can use the repository root as its Root Directory and Docker Context,
with `./Dockerfile` as its Dockerfile Path (the defaults). This fixes the
“failed to read dockerfile” error caused by the API Dockerfile previously
existing only under `backend/`. Configure the service's PostgreSQL
`DATABASE_URL`, a random `JWT_SECRET` of at least 32 characters, and a private
`PORTAL_ACCESS_PASSWORD` of at least 16 characters. Production mode also
requires `SMTP_HOST` and `SMTP_FROM`. Deploy the frontend separately using
`frontend/Dockerfile`, and set its API URL to the deployed API address.

```powershell
# terminal 1 — API
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000

# terminal 2 — dashboard
cd frontend
npm install
npm run dev
```

Open the dashboard at `http://localhost:5173` and API docs at `http://localhost:8000/docs`.

### Authentication portals

The frontend provides separate entry points for each role:

| Role | Portal |
| --- | --- |
| Super Admin | `/admin/login` |
| Host Admin | `/host/login` |
| Judge | `/judge/login` |
| Student | `/student/login` |
| Student registration | `/student/register` |

Roles are enforced by the API using the authenticated account and persisted session, not a role selected in the browser. Super Admins can open the other portal interfaces using Portal Access while retaining their server-side administrator identity, and use the sidebar's **Back to Super Admin** control to return without signing out. Host Admins are restricted to their own hackathons, Judges to assigned hackathons, and Students to their own profile and submissions.

Authentication uses short-lived access cookies and rotating refresh cookies; both are HTTP-only. The Super Admin, Host Admin, and Judge sign-in pages also require a shared `PORTAL_ACCESS_PASSWORD`, configured only in the backend environment (at least 16 characters for production/staging). It is checked by the API and is not a replacement for each user's account password. Configure `SMTP_HOST`, `SMTP_FROM`, and related SMTP values for password-recovery email. Production/staging requires a strong `JWT_SECRET`, PostgreSQL `DATABASE_URL`, and SMTP configuration. Configure `REDIS_URL` to share rate limits across API instances; without Redis, the limiter is process-local.

**Scaling limitation:** domain collections are still cached in process-local dictionaries and persisted as changed snapshots. With PostgreSQL enabled, account/session checks and host/judge ownership checks read current records from the database, but most domain reads and writes still use the local cache. PostgreSQL persistence alone therefore does not make multiple API replicas safe. Run one API instance for this MVP until all route reads/writes use shared request-scoped storage and concurrency tests pass.

For a non-demo deployment, migrate the database and create the initial Super Admin explicitly:

```powershell
cd backend
alembic upgrade head
$env:BOOTSTRAP_ADMIN_EMAIL = "admin@example.com"
$env:BOOTSTRAP_ADMIN_NAME = "Platform Administrator"
$env:BOOTSTRAP_ADMIN_PASSWORD = "use-a-unique-password-of-at-least-16-characters"
python -m app.bootstrap_admin
```

Remove the bootstrap environment values after provisioning. Bootstrap refuses to run when an administrator already exists. Demo accounts are only loaded in development; their passwords are defined in `backend/app/store.py`.

### Demo accounts

| Role | Email |
| --- | --- |
| Organizer | host@hackeval.ai |
| Judge | judge@hackeval.ai |
| Participant | participant@hackeval.ai |
| Admin | admin@hackeval.ai |

Demo passwords are defined in `backend/app/store.py` for local development.

## Evaluation safety and transparency

Scores and fraud signals are decision support, not automatic decisions. Every evaluation contains criterion-level reasoning; every manual judge update writes an audit record. The `/api/sandbox/run` API refuses execution until `SANDBOX_RUNNER_URL` points to a purpose-built runner which enforces network isolation, read-only temporary filesystems, memory/CPU limits, process limits, and timeouts.

The runner now accepts only an artifact identifier and structured test input.
It uses fixed Python, Node.js, Java, or C++ toolchains, never a caller-provided
shell command, and returns per-test stdout, stderr, exit code, and pass/fail
status. The source input volume is mounted read-only; build and execution
happen only inside the restricted runner container.

## Production follow-up

The MVP path is complete, including real GitHub analysis, validated AI-provider
responses, and a Docker-isolated runner. Before a public deployment:

1. Run the relational database migration with `cd backend; alembic upgrade head`.
2. Configure a permission-scoped `GITHUB_TOKEN` and an approved LLM provider.
3. Keep the sandbox as a separate rootless-container service; never attach the
   backend to a host Docker socket.
4. Replace local JSON uploads with object storage and asynchronous processing
   for pitch/video extraction.
5. Add deployment monitoring, secret rotation, rate limiting, and a managed
   PostgreSQL backup policy.

Authentication endpoints include an in-process rate limit for local and
single-instance deployments. Multi-instance deployments should move this
counter to Redis so all API replicas share the same limit.

The AI evaluation adapter accepts either the evaluation JSON object directly or an
OpenAI-compatible chat response whose first choice contains that JSON. Responses
are validated against the configured rubric and score bounds; invalid provider
responses are explicitly marked as `demo_fallback` rather than being persisted as
trusted evaluations.

### PostgreSQL migrations

Set `DATABASE_URL` to the PostgreSQL connection string and apply the schema before
starting the API:

```powershell
cd backend
$env:DATABASE_URL = "postgresql+psycopg://hackeval:hackeval@localhost:5432/hackeval"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

The relational schema stores users, hackathons, teams, submissions, uploads, and
authentication records in separate tables. The existing JSON file remains the
local fallback when `DATABASE_URL` is not configured.

**Persistence limitation:** relational saves now update only changed rows in a
transaction, rather than deleting and reinserting every table. API handlers still
read and mutate process-wide in-memory dictionaries, however, so newly created
records are not immediately visible to other workers and simultaneous edits to
the same record can conflict. Do not run multiple API workers for production
traffic until the handlers use request-scoped database transactions and the
deployment has been tested for concurrency and recovery.

### Google Cloud deployment

For a production deployment, use the supplied [Google Cloud infrastructure
configuration](./infra/gcp/README.md). It provisions Cloud Run services, private
Cloud SQL, Memorystore Redis, private versioned Cloud Storage, VPC access, and
Secret Manager bindings. The backend automatically uses Cloud Storage when
`GCS_BUCKET` is set and retains local disk storage for development.

Cloud integration checks are opt-in:

```powershell
$env:RUN_CLOUD_INTEGRATION_TESTS = "1"
$env:CLOUD_API_URL = "https://YOUR_BACKEND.run.app"
$env:CLOUD_FRONTEND_URL = "https://YOUR_FRONTEND.run.app"
cd backend
pytest -q tests/test_cloud_integration.py
```
