# NxtWave Resume Enhancer

A platform where students improve resumes for placements: upload a PDF (or build one
from a verified portfolio), optionally set a target (JD / role / company), and receive
an overall score, per-section scores, and individually accept/reject-able suggestions.
Master storage holds the student's verified portfolio behind a binary admission gate.

Full product roadmap and architecture principles: [`project_summary.md`](project_summary.md).

**Status: Milestone 0 complete** — monorepo skeleton, auth, Postgres + Celery/Redis wiring,
global API error envelope, CI, and the authenticated frontend shell.
The complete build log — every file and every decision explained, with alternatives —
is in [`docs/MILESTONE_0.md`](docs/MILESTONE_0.md).

## Stack

| Layer | Technology |
|---|---|
| Backend | Django 5.2 + Django REST Framework, `/api/v1/` versioned routes |
| Auth | JWT (SimpleJWT): rotation + blacklist, email-login custom `User` |
| Data | PostgreSQL 16 (jsonb for documents later, relational elsewhere) |
| Async | Celery 5.5 + Redis (broker db0, results db1) |
| Frontend | React 19 + Vite + TypeScript, React Router 7, TanStack Query 5, axios |
| Quality | ruff + pytest (backend), ESLint + Prettier + Vitest (frontend), GitHub Actions |

## Repository layout

```
backend/
  config/              Django project: settings split (base/dev/prod/test), urls, celery
  apps/
    common/            error envelope, health check, seed command, demo Celery tasks
    accounts/          custom email-login User, register/login/refresh/logout/me
    spine/ …           10 empty domain apps, one per milestone (docstring says which)
frontend/
  src/api/             axios client (JWT attach + single-flight refresh), typed endpoints
  src/auth/            AuthProvider (TanStack Query), route guards, token storage
  src/pages/           Login, Register, Dashboard, My Portfolio, Resume Runs
scripts/dev_services.sh  start/stop the local Postgres + Redis
infra/docker-compose.dev.yml  optional Docker alternative for the same services
.github/workflows/ci.yml      backend + frontend CI jobs
```

## Prerequisites

This machine was provisioned **without admin rights** — everything user-scoped:

- **uv** (Python toolchain; manages Python 3.13 itself) — `~/.local/bin`
- **Node 22 LTS** — `~/.local/opt/node-*`, symlinked into `~/.local/bin`
- **PostgreSQL 16** — built from source into `~/.local/pgsql`, data in `~/.local/var/postgres`
- **Redis 8** — built from source, binaries in `~/.local/bin`, config `~/.local/etc/redis.conf`

On a machine with Homebrew/Docker, `brew install uv node postgresql@16 redis` or
`docker compose -f infra/docker-compose.dev.yml up -d` are equivalent; the app only
needs `DATABASE_URL` and the Redis URLs to point somewhere real.

Dev database: `resume_enhancer` / role `resume_enhancer` (password `resume_enhancer`,
`CREATEDB` so pytest can make throwaway test databases).

## Getting started

```bash
make services-up      # start local Postgres + Redis
make bootstrap        # uv sync + npm install (+ creates backend/.env from the example)
make migrate          # apply database migrations
make seed             # demo accounts: student@example.com / admin@example.com (NxtWave#Dev2026)

make be-run           # Django API        → http://localhost:8000
make worker           # Celery worker (separate terminal)
make fe-run           # React frontend    → http://localhost:5173
```

Then open http://localhost:5173 — register or sign in with the seeded student.
Interactive API docs (dev only): http://localhost:8000/api/v1/docs/ · Django admin: `/admin/`.

`make help` lists every target (tests, lint, format, service control).

## API conventions (frozen in M0 — later milestones rely on these)

- **Versioned routes:** everything under `/api/v1/`.
- **Error envelope:** every error body is `{"code", "message", "details"}` — DRF
  exceptions, 404s on unknown routes, crashes, all of it. Field errors arrive in
  `details` keyed by field name.
- **Secure by default:** endpoints require auth unless explicitly opened
  (register, login, refresh, health).
- **Auth flow:** `POST /auth/register/` and `/auth/login/` return `{user, tokens}`;
  refresh rotates the refresh token and blacklists the old one; logout blacklists.
- **Health:** `GET /api/v1/health/` → `{status, checks:{database, redis}}` (503 when degraded).

## Testing & linting

```bash
make test    # backend pytest (34 tests) + frontend vitest
make lint    # ruff check + format check, eslint + prettier check — same as CI
make fmt     # auto-format everything
```

CI (`.github/workflows/ci.yml`) runs both suites on every push to `main` and every PR,
against the same Postgres 16 / Redis 8 the compose file and this machine use.

## Decisions made in M0 (defaults where the roadmap left room)

- **JWT over DRF TokenAuth** — stateless access + rotating refresh with blacklist,
  ready for mobile clients and horizontal scaling.
- **Custom `User` with email login** (no username) — must exist before the first
  migration; students sign in with email + password (v1 decision).
- **Apps namespaced under `backend/apps/`** — keeps the project root clean; each of
  the 10 future domain apps exists now (empty) so INSTALLED_APPS, imports, and
  migration paths never move again.
- **`common` app added** beyond the 11 in the roadmap — home for the envelope,
  health, and seeding; cross-cutting code never lands in domain apps.
- **uv for Python** — lockfile (`uv.lock`) committed; CI uses `uv sync --frozen`.
- **Tokens in localStorage (frontend)** — accepted v1 tradeoff, documented in
  `src/auth/tokens.ts`; httpOnly-cookie sessions are the hardening-milestone upgrade.
- **Throttling on** from day one (anon 60/min, user 240/min, auth endpoints 20/min);
  the full rate-limit/security pass is Milestone 11.

## Milestone progress

- [x] **M0 — Foundation & project skeleton** (this)
- [ ] M1 — Data spine: ResumeDoc schema, template registry, versioning
- [ ] M2 — Shared AI service layer
- [ ] M3 — Master storage + admission gate
- [ ] M4 — Ingestion (upload + build paths)
- [ ] M5 — Context assembly
- [ ] M6 — Evaluation (ATS + match + reconciliation)
- [ ] M7 — Scoring + suggestions
- [ ] M8 — Generation
- [ ] M9 — Rendering
- [ ] M10 — Pipeline orchestration
- [ ] M11 — Production hardening & launch readiness
