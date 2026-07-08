# Milestone 0 — Complete Build Log & Decision Record

This document explains **everything** that was built for Milestone 0: every tool
installed, every file written, every setting chosen, and every decision made —
including the alternatives that were rejected and why. If you read this top to
bottom you should be able to explain any line in the repository.

The product roadmap itself lives in [`project_summary.md`](../project_summary.md).
This file is about *how M0 was implemented*, not *what the product is*.

---

## Table of contents

1. [Machine setup — the global toolchain](#1-machine-setup--the-global-toolchain)
2. [Repository layout](#2-repository-layout)
3. [Root-level files](#3-root-level-files)
4. [Backend, file by file](#4-backend-file-by-file)
5. [Frontend, file by file](#5-frontend-file-by-file)
6. [CI pipeline](#6-ci-pipeline)
7. [What was verified live](#7-what-was-verified-live)
8. [Decision record (with alternatives)](#8-decision-record-with-alternatives)
9. [Known tradeoffs and when they get fixed](#9-known-tradeoffs-and-when-they-get-fixed)
10. [Quick command reference](#10-quick-command-reference)

---

## 1. Machine setup — the global toolchain

### The constraint that shaped everything

The Mac had **nothing installed** (only Apple's git and Python 3.9) and, critically:

- **No Homebrew**, and
- **sudo requires a password** — so nothing could be installed system-wide
  non-interactively.

Instead of blocking on an admin password, the entire toolchain was installed
**user-scoped under `~/.local`** — no admin rights needed, fully functional, and
easy to remove later. Xcode Command Line Tools (clang + make) were already
present, which made compiling from source possible.

### What "global" vs "local" means in this project

| Scope | What lives there | Why |
|---|---|---|
| **Global (user-level, `~/.local`)** | Language runtimes (Python via uv, Node), services (PostgreSQL, Redis) | Shared across all projects on the machine; a project must never bundle its own database server |
| **Local (inside the repo)** | `backend/.venv` (Python packages), `frontend/node_modules` (JS packages) | Pinned per project by lockfiles; two projects can use different Django versions without conflict |

### Exactly what was installed and where

| Tool | Version | Location | How |
|---|---|---|---|
| **uv** | 0.11.x | `~/.local/bin/uv` | Official installer script (`astral.sh/uv`). uv is the Python package/toolchain manager: it downloads Python itself, creates `.venv`, resolves dependencies, writes the lockfile |
| **Python** | 3.13 | managed by uv (`~/.local/share/uv/python/…`) | `backend/.python-version` says `3.13`; uv fetches a standalone CPython automatically on `uv sync` |
| **Node.js** | 22 LTS (22.23.1) | `~/.local/opt/node-v22…`, symlinked as `~/.local/bin/{node,npm,npx}` | Official prebuilt tarball from nodejs.org — deterministic, no compiler needed |
| **PostgreSQL** | 16.14 | `~/.local/pgsql` (binaries), `~/.local/var/postgres` (data), log at `~/.local/var/log/postgres.log` | **Compiled from source** (`./configure --prefix=$HOME/.local/pgsql --without-icu --with-libedit-preferred --with-system-tzdata=/usr/share/zoneinfo`) |
| **Redis** | 8.8.0 | `~/.local/bin/redis-{server,cli}`, config `~/.local/etc/redis.conf`, data `~/.local/var/redis` | **Compiled from source** (`make`) |

Why those PostgreSQL configure flags:

- `--without-icu` — ICU (Unicode collation library) isn't on the machine and
  isn't needed for v1; avoids a large extra dependency build.
- `--with-libedit-preferred` — macOS ships libedit, so `psql` still gets line
  editing/history without needing GNU readline.
- `--with-system-tzdata` — use macOS's own timezone database instead of a
  bundled copy that would go stale.

Why PostgreSQL **16** specifically: it's the mature LTS-ish line, Django 5.2
supports it fully, and CI + `infra/docker-compose.dev.yml` use the identical
`postgres:16` image — dev, CI, and (later) prod all match.

`~/.zshrc` gained two `PATH` lines (`~/.local/bin` and `~/.local/pgsql/bin`) so
every new terminal finds the tools.

### The database that was created

```
role:     resume_enhancer   (LOGIN, CREATEDB, password: resume_enhancer)
database: resume_enhancer   (owner: resume_enhancer)
```

`CREATEDB` matters: pytest creates a throwaway `test_resume_enhancer` database
for every test run and drops it afterwards — that requires the privilege.
These are **development credentials on localhost only**; production values come
from environment variables (see §4.13).

### Controlling the services

```bash
make services-up / services-down / services-status   # or directly:
scripts/dev_services.sh up|down|status
```

The script pings each service before acting, so it is idempotent (running `up`
twice never starts two servers). On a machine with Docker, the same services
can run via `docker compose -f infra/docker-compose.dev.yml up -d` — same
versions, same credentials; the app cannot tell the difference.

---

## 2. Repository layout

```
resume_enhancer/
├── project_summary.md          # the product roadmap (the spec) — untouched source of truth
├── README.md                   # quick start + conventions + milestone tracker
├── docs/MILESTONE_0.md         # this document
├── Makefile                    # every dev command behind a short target
├── .editorconfig               # indentation/encoding rules any editor respects
├── .gitignore                  # venvs, node_modules, .env, build artifacts, caches
├── .github/workflows/ci.yml    # GitHub Actions: backend + frontend jobs
├── scripts/dev_services.sh     # start/stop the ~/.local Postgres + Redis
├── infra/docker-compose.dev.yml# optional Docker alternative for those services
│
├── backend/
│   ├── pyproject.toml          # dependencies + ruff + pytest config (one file)
│   ├── uv.lock                 # exact pinned versions — committed, CI installs from it
│   ├── .python-version         # "3.13" — uv reads this
│   ├── .env / .env.example     # real env (ignored) / documented template (committed)
│   ├── manage.py               # Django CLI entry (defaults to dev settings)
│   ├── conftest.py             # shared pytest fixtures (api_client, user, auth_client)
│   ├── config/                 # the Django *project* (no business logic here)
│   │   ├── __init__.py         # imports the Celery app (binding trick, see §4.3)
│   │   ├── celery.py           # Celery application
│   │   ├── settings/           # base.py + dev.py + prod.py + test.py
│   │   ├── urls.py             # /api/v1/ routing + JSON error handlers
│   │   ├── wsgi.py / asgi.py   # server entry points (default to prod settings)
│   └── apps/                   # all Django apps, namespaced under one package
│       ├── common/             # envelope, health, seed, demo tasks (cross-cutting)
│       ├── accounts/           # User model + auth endpoints (fully built)
│       └── spine/ ai/ storage/ ingestion/ context/ evaluation/
│           suggestions/ generation/ rendering/ pipeline/
│                               # 10 empty skeletons — one per future milestone
│
└── frontend/
    ├── package.json            # dependencies + scripts
    ├── package-lock.json       # exact pinned versions — committed, CI uses npm ci
    ├── vite.config.ts          # dev server + build + test runner config
    ├── tsconfig*.json          # TypeScript strict config (3-file split, see §5.2)
    ├── eslint.config.js        # flat-config ESLint
    ├── .prettierrc.json        # formatting rules
    ├── .env.example            # VITE_API_BASE_URL override (optional)
    ├── index.html              # single page Vite injects the bundle into
    └── src/
        ├── main.tsx            # React root
        ├── App.tsx             # providers + route table
        ├── api/                # types.ts, client.ts (axios), auth.ts (endpoints)
        ├── auth/               # tokens.ts, context.ts, AuthProvider.tsx, useAuth.ts, guards.tsx
        ├── components/         # AppLayout (sidebar shell)
        ├── pages/              # Login, Register, Dashboard, Portfolio, Runs, NotFound
        ├── styles/global.css   # design tokens + all styling
        └── test/               # vitest setup + provider-wrapped render helper
```

---

## 3. Root-level files

### `.gitignore`
Blocks from version control: Python caches and `.venv`, `node_modules` and
`dist`, **`.env` files** (secrets never enter git — `.env.example` is
explicitly re-allowed with `!.env.example`), build artifacts, editor/OS noise.

### `.editorconfig`
Editor-agnostic formatting floor: UTF-8, LF line endings, final newline,
4-space Python, 2-space web files, tabs for Makefiles (make *requires* tabs).

### `Makefile`
Single entry point for every routine action so nobody memorizes long commands.
`make help` greps the `##` comments and prints a menu. Backend targets always
run through `uv run` (no venv activation needed); frontend targets through npm.
Notable: `make bootstrap` = install both stacks + create `backend/.env` from
the example if missing; `make lint` runs **exactly** what CI runs.

### `scripts/dev_services.sh`
~40 lines of bash managing the user-scoped Postgres (`pg_ctl`) and Redis. Each
action checks liveness first (`pg_ctl status`, `redis-cli ping`), making every
command safe to re-run. Fails loudly (`set -euo pipefail`).

### `infra/docker-compose.dev.yml`
The *optional* Docker path for dev services. Exists for teammates whose
machines have Docker, and to document (as code) exactly which images and
credentials CI uses. Includes healthchecks so `depends_on`-style tooling works
later. App containers (Django/worker/frontend images) are deliberately **not**
here — Dockerizing the app itself is Milestone 11 scope.

---

## 4. Backend, file by file

### 4.1 `pyproject.toml` — dependencies and tool config in one place

**Runtime dependencies — why each one:**

| Package | Why it's here |
|---|---|
| `django >=5.2,<6` | The framework. 5.2 is the current LTS line — security fixes until ~2028; the `<6` cap prevents an accidental major-version jump |
| `djangorestframework` | The API layer: serializers, viewsets, permissions, throttling |
| `djangorestframework-simplejwt` | JWT tokens: access + refresh, rotation, blacklist app |
| `django-cors-headers` | The browser blocks cross-origin calls (React on :5173 → API on :8000) unless the server sends CORS headers; this middleware adds them for allowed origins only |
| `django-environ` | Reads configuration from environment variables / `.env`; parses `DATABASE_URL` into Django's `DATABASES` dict |
| `drf-spectacular` | Generates the OpenAPI schema + Swagger UI at `/api/v1/docs/` (dev) — living API documentation for anyone building against the backend |
| `psycopg[binary] >=3.2` | PostgreSQL driver, v3 (current generation, Django 5.2-native). `[binary]` ships prebuilt wheels so nothing needs compiling on install |
| `celery[redis] >=5.5` | Async task queue + the Redis transport extra. All pipeline steps (M10) run through it |

**Dev-only dependencies** (`[dependency-groups].dev` — the modern PEP-735
equivalent of “requirements-dev.txt”; `uv sync` installs them locally, they
never reach production images): `pytest`, `pytest-django`, `ruff`.

**`[tool.uv] package = false`** — this project is an *application*, not an
installable library; uv manages the venv without trying to build/install the
project itself.

**Ruff config** — one tool does linting *and* formatting (replaces
flake8 + isort + black + pyupgrade). Line length 100 (Django code reads better
than at 79). Rule families enabled and why:

| Rules | Catch |
|---|---|
| `E, W, F` | pycodestyle + pyflakes basics (unused imports, undefined names) |
| `I` | import ordering (deterministic diffs) |
| `UP` | outdated syntax for the targeted Python (e.g. old-style `Optional[X]`) |
| `B` | bugbear — real bug patterns (mutable default args, useless expressions) |
| `C4` | inefficient comprehensions |
| `DJ` | Django-specific pitfalls (e.g. models without `__str__`) |
| `SIM` | needlessly complex code (`if x: return True else: return False`) |
| `T20` | stray `print()` — production code must log, not print |
| `RUF` | ruff-native (e.g. mutable class attribute defaults — caught a real one in the User model) |

Migrations are excluded — they're generated code.

**Pytest config**: `DJANGO_SETTINGS_MODULE = config.settings.test` (tests can
never accidentally run against dev settings), `pythonpath = ["."]` (so `apps.*`
and `config.*` import from the repo without installing the project).

### 4.2 Entry points: `manage.py`, `wsgi.py`, `asgi.py`

All three set `DJANGO_SETTINGS_MODULE` **only as a default** (`setdefault`) —
an explicit environment variable always wins. The defaults differ on purpose:

- `manage.py` → **dev** settings: humans run `manage.py` at keyboards.
- `wsgi.py`/`asgi.py` → **prod** settings: app servers (gunicorn/uvicorn) load
  these. If a deployment forgets to configure its environment, it fails
  **loudly** (prod settings demand real env vars) instead of silently booting
  with `DEBUG=True` — the classic catastrophic misconfiguration.

### 4.3 `config/__init__.py` + `config/celery.py` — the Celery wiring

`celery.py` creates the Celery app with three standard moves:

1. `Celery("resume_enhancer")` — the app instance.
2. `config_from_object("django.conf:settings", namespace="CELERY")` — Celery
   reads every Django setting starting with `CELERY_`. One config system, not
   two.
3. `autodiscover_tasks()` — finds a `tasks.py` in every `INSTALLED_APPS` entry
   automatically; future milestones add tasks without touching this file.

`config/__init__.py` imports the app at package-import time. This is the
documented Celery+Django pattern: it guarantees the app exists before any
`@shared_task` decorator runs, so tasks bind to *this* app no matter how the
process started (web server, worker, shell, tests).

### 4.4 `config/settings/base.py` — every block explained

**`env` + `read_env`** — django-environ reads `backend/.env` *if present*
(local convenience); CI and production set real environment variables and have
no file. Precedence: real env > `.env` file.

**`SECRET_KEY`** has an *insecure default* in base ("django-insecure-dev-only-key")
so a fresh clone can run `manage.py` immediately — but `prod.py` **re-reads it
with no default**, so production cannot start without a real key. Best of both:
zero-friction dev, fail-loud prod.

**`DEBUG = False` in base** — safety-first default; only `dev.py` turns it on.

**`INSTALLED_APPS`** order: Django contribs → third-party → local. All 12
local apps are registered from day one (even the 10 empty ones) so that
`INSTALLED_APPS`, import paths, and migration directories **never move again**
— later milestones fill folders in instead of restructuring. Each skeleton
line carries a comment naming its milestone.
`rest_framework_simplejwt.token_blacklist` is an app because blacklisted
tokens are *rows in the database* (two tables; see §4.11).

**`MIDDLEWARE`** order matters:
- `SecurityMiddleware` first (sets security headers on every response).
- `CorsMiddleware` **above `CommonMiddleware`** — CORS preflight requests
  (`OPTIONS`) must be answered before anything else can redirect or reject
  them; this placement is a django-cors-headers requirement.
- The rest is Django's standard stack (sessions and CSRF stay enabled because
  the **admin site** uses them; the API itself is JWT-only and stateless).

**`DATABASES`** — parsed from `DATABASE_URL` (12-factor style: one variable
holds engine+user+password+host+name, trivially different per environment).
Two overrides:
- `ATOMIC_REQUESTS = True` — every request runs inside a transaction; if a
  view crashes halfway, everything rolls back. For a pipeline that writes
  multi-row state (runs, versions, suggestions), partial commits would be
  poison. The cost (a transaction per request) is negligible at this scale.
- `CONN_MAX_AGE` — 0 in dev (fresh connection each request, simplest), 60s in
  prod (connection reuse; a real pool arrives with M11 if needed).

**`AUTH_USER_MODEL = "accounts.User"`** — the single most
important-to-do-now setting: Django hard-requires the custom user model to
exist **before the first migration**; retrofitting it later is a documented
nightmare (rewriting FK history). This is why `accounts` was fully built in M0.

**`AUTH_PASSWORD_VALIDATORS`** — the milestone's "password rules": minimum 8
chars, not similar to email/name (`user_attributes` pointed at our custom
fields), not in the 20k-common-passwords list, not all-numeric. Enforced in
the registration serializer via `validate_password()` (§4.9).

**`TIME_ZONE = "UTC"`, `USE_TZ = True`** — store and serve UTC always; the
browser localizes. Mixing local timezones into stored data is unrecoverable.

**`REST_FRAMEWORK`** block:
- `DEFAULT_AUTHENTICATION_CLASSES` = JWT only — one auth mechanism, no
  session/token ambiguity.
- `DEFAULT_PERMISSION_CLASSES` = `IsAuthenticated` — **secure by default**:
  a new endpoint written in M6 that forgets permissions is *private*, not
  public. Register/login/health explicitly opt out with `AllowAny`.
  (This default actually caught a bug in M0's own test suite — see §4.12.)
- `DEFAULT_RENDERER_CLASSES` = JSON only in base; dev adds the browsable HTML
  renderer (§4.5).
- `EXCEPTION_HANDLER` = the global envelope (§4.7) — the setting that makes
  *every* DRF error come out as `{code, message, details}`.
- Pagination: page-number, 20/page — a harmless default that M3's portfolio
  list will use.
- Throttling on from day one: anonymous 60/min, authenticated 240/min, and a
  stricter `auth` scope (20/min) that register/login/refresh use — basic
  brute-force protection now; the real rate-limit pass is M11.
- `TEST_REQUEST_DEFAULT_FORMAT = "json"` — tests post JSON by default.

**`SIMPLE_JWT`** block:
- Access 60 min / refresh 14 days (both tunable by env var without code).
- `ROTATE_REFRESH_TOKENS + BLACKLIST_AFTER_ROTATION` — every refresh issues a
  *new* refresh token and kills the old one. A stolen refresh token stops
  working the moment the legitimate client refreshes; replay is detectable.
- `UPDATE_LAST_LOGIN` — keeps `last_login` current for future analytics.

**Celery block** — JSON serialization only (never pickle — arbitrary-code
execution risk), UTC, `task_track_started` (visible STARTED state for M10's
progress UI), 5-minute global hard time limit (pipeline steps set their own in
M10), results expire after an hour (Redis hygiene), broker on Redis **db 0**
and results on **db 1** (`…/0` vs `…/1` — separable later without code
changes). `broker_connection_retry_on_startup` silences a Celery 6 deprecation
warning while keeping retry behavior.

**`REDIS_URL`** exists separately from the broker URLs on purpose: the health
check pings "Redis the service", and later milestones may add caching on
another db index. Infrastructure can split these three URLs across servers
someday purely via env vars.

**`LOGGING`** — console handler (12-factor: processes write to stdout; the
platform aggregates), level via `DJANGO_LOG_LEVEL` env var,
`django.request` capped at WARNING because the envelope handler already logs
API errors with more context. Structured JSON logging is M11.

### 4.5 `dev.py` — development overrides

`DEBUG=True`; hosts localhost/127.0.0.1; CORS allows the two Vite origins
(localhost *and* 127.0.0.1 — browsers treat them as different origins);
**BrowsableAPIRenderer** added so a human opening an endpoint in a browser
gets an explorable HTML page; emails print to console.

### 4.6 `prod.py` — the production contract

Re-reads `SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`,
`CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` **with no defaults** — missing
any of them means the process refuses to boot. TLS hardening: HSTS (30 days to
start — deliberately short until the domain setup is proven, raised in M11),
secure cookies, SSL redirect honoring `X-Forwarded-Proto` (TLS terminates at a
reverse proxy). This file is the *contract* M11's deployment work must satisfy;
actual Docker images/hosting are M11 scope.

### 4.7 `test.py` — test isolation

`DEBUG=False` (tests must exercise production-like error paths!); MD5 password
hasher (hashing dominates user-creation time in tests; MD5 is fine when the
data is throwaway); **`CELERY_TASK_ALWAYS_EAGER=True`** — tasks execute
synchronously in-process so tests are fast and deterministic (the *real*
broker round-trip was verified live instead — §7); throttling off (tests fire
bursts on purpose); a pinned CORS origin the CORS tests assert against;
long-enough SECRET_KEY to keep PyJWT's HMAC-length warning quiet.

### 4.8 `config/urls.py`

- Everything under **`/api/v1/`** — versioned from day one so a future v2 can
  mount beside v1 without breaking existing clients.
- `admin/` — Django admin (M3's review queue will live here).
- Schema (`/api/v1/schema/`) + Swagger UI (`/api/v1/docs/`) mounted **only
  when DEBUG** — no public API documentation in production.
- `handler400/403/404/500 = apps.common.error_views.*` — Django-level errors
  (unknown routes, crashes outside DRF) return the JSON envelope too. An API
  backend must never answer with an HTML error page. (Exception: with
  `DEBUG=True` Django intentionally shows its technical debug pages — dev
  convenience; the envelope path is what tests assert with `DEBUG=False`.)

### 4.9 The `apps/` package pattern

Every app lives under `backend/apps/` with `name = "apps.<x>"` and an explicit
`label = "<x>"`. Why:

- The repo root stays clean (`config/` + `apps/` + metadata, nothing else).
- Labels stay short, so model references read `accounts.User`, tables get
  sane names, and `AUTH_USER_MODEL` doesn't care about the namespace.
- Each skeleton app's `__init__.py` docstring states its purpose and its
  milestone — code as documentation:

| App | Milestone | Will contain |
|---|---|---|
| `spine` | M1 | ResumeDoc JSON schema, template registry, document versioning |
| `ai` | M2 | `AIClient`, prompt registry, budgets, LLM call logging |
| `storage` | M3 | Portfolio items + the admission gate pipeline |
| `ingestion` | M4 | PDF upload parsing, build-from-portfolio path |
| `context` | M5 | TargetProfile, hiring intel, assessments, course catalog |
| `evaluation` | M6/M7 | ATS engine, reconciliation, match engine, composite scoring |
| `suggestions` | M7 | edit/swap/course/portfolio suggestion generation |
| `generation` | M8 | Grounded build/edit generation |
| `rendering` | M9 | HTML→PDF rendering with clickable links |
| `pipeline` | M10 | The Run state machine + Celery step tasks |

Each contains only `__init__.py` (docstring), `apps.py` (config class),
`models.py` (comment placeholder), `migrations/__init__.py`. They are already
in `INSTALLED_APPS`, so adding real models later requires zero re-plumbing.

**Why the extra `common` app (12th, not in the roadmap's list):** the roadmap's
11 apps are *domain* apps. The error envelope, health check, seeding, and demo
tasks belong to no domain — parking them in a domain app would create false
coupling. `common` holds cross-cutting infrastructure only; domain logic is
banned from it (stated in its docstring).

### 4.10 `apps/common/` — the envelope and operations

**`exceptions.py`** — the heart of the error contract. Three paths:

1. **DRF exceptions** (validation, auth, throttle, 404 from views…): DRF's own
   handler builds the response (correct status + headers like
   `WWW-Authenticate`), then the body is *reshaped* into the envelope. Reusing
   DRF's response object (rather than building a new one) preserves headers
   and, importantly, DRF's transaction-rollback bookkeeping under
   `ATOMIC_REQUESTS`.
2. **Non-API exceptions** (a genuine bug): with `DEBUG=True` return `None` so
   Django shows the developer traceback page; otherwise **log with full stack
   trace** and return a `server_error` envelope — clients never see raw HTML,
   and nothing is swallowed silently.
3. **Django-level errors** outside DRF entirely → `error_views.py` (below).

Detail decisions inside:
- `ValidationError` → code `validation_error`, message "One or more fields are
  invalid.", and **`details` = the field→errors map** — the frontend renders
  errors under the exact fields (`details.email`, `details.password`…). List
  or scalar details are normalized under `non_field_errors` so clients handle
  exactly one shape.
- `Throttled` → `details.wait_seconds` so a client could show "try again in
  N s".
- SimpleJWT's errors carry a nested dict (`{"detail": …, "code":
  "token_not_valid", …}`); `_extract_code` digs the real code out so expired
  tokens are distinguishable (`token_not_valid`) from missing auth
  (`not_authenticated`) — the frontend's refresh logic depends on the 401
  status either way, and debugging depends on the code.
- `error_payload()` is exported and reused by anything that needs to emit the
  shape manually (the Django-level handlers use it) — one definition, no
  drift.

**`error_views.py`** — four tiny functions returning `JsonResponse` envelopes
for handler400/403/404/500. This is what answers `/api/v1/nowhere/` with
`{"code": "not_found", …}` instead of Django's HTML.

**`views.py` (HealthView)** — `GET /api/v1/health/`, `AllowAny`, throttling
disabled (monitors poll it). Checks the two hard dependencies directly:
`SELECT 1` on Postgres, `PING` on Redis (2-second timeouts so a dead Redis
can't hang the endpoint). Healthy → 200 `{"status":"ok","checks":{…}}`;
anything down → **503** with per-check booleans, so an uptime monitor sees
*which* dependency died. Broad `except Exception` is deliberate here — a
health check's job is "up or not", and every failure mode is logged.

**`tasks.py`** — `ping()` (returns `{"pong": true, "at": <timestamp>}`) and
`add(x, y)`. They exist to *prove the wiring*: broker → worker → result
backend → caller. They live in `common` (not `pipeline`) because they're
infrastructure demos, not pipeline steps; M10 owns real tasks.

**`management/commands/seed_dev.py`** — `make seed`. Creates
`admin@example.com` (superuser) and `student@example.com` (student), both with
password `NxtWave#Dev2026` (overridable via `--password`). Design points:
**idempotent** (checks existence before creating — safe to run forever),
**guarded** (refuses to run when `DEBUG=False` unless `--force`, so it can
never seed production by accident), and extensible (M1 adds templates, M3 adds
portfolio fixtures, into this same command). Uses `create_superuser`/
`create_user` so passwords are properly hashed.

### 4.11 `apps/accounts/` — identity, in full

**`models.py`.** Decision: **email is the login identifier; there are no
usernames** — students think in emails, and a second identifier is pure
friction. Implementation extends `AbstractBaseUser + PermissionsMixin` rather
than `AbstractUser`, because `AbstractUser` drags in `username`,
`first_name`/`last_name` and its username-centric manager; stripping it fights
the framework. Building up from the base gives exactly the fields the product
needs and nothing else:

- `email` (unique), `full_name` (one field — Indian names don't split cleanly
  into first/last), `is_active`, `is_staff`, `date_joined`.
- `PermissionsMixin` keeps groups/permissions/superuser — the admin site and
  M3's review queue need them.
- `UserManager._create_user` **lowercases email** before saving — combined
  with the serializer doing the same on input, emails are case-insensitively
  unique *by construction* (see the serializer note below).
- `REQUIRED_FIELDS = ["full_name"]` makes `createsuperuser` prompt for it.
  (Annotated `ClassVar` — ruff correctly flagged the mutable class attribute.)

**`serializers.py`.**
- `UserSerializer` — the public shape of a user (`id, email, full_name,
  date_joined`), everything read-only. Password never appears in any response.
- `RegisterSerializer` — three deliberate subtleties:
  1. `password = CharField(write_only=True, trim_whitespace=False)`:
     `write_only` keeps it out of responses; `trim_whitespace=False` because
     DRF strips whitespace by default and a password ending in a space would
     otherwise be silently altered.
  2. **`validate_email` lowercases *then* checks uniqueness itself.** Why not
     rely on the model's automatic `UniqueValidator`? Ordering: the automatic
     validator runs on the *raw* input, so `Foo@x.com` wouldn't match an
     existing `foo@x.com` and the duplicate would only explode at the database
     constraint (a 500, not a field error). The explicit lowercase-then-check
     turns case-variant duplicates into a clean
     `details.email = ["A user with this email address already exists."]`.
  3. **`create()` catches `IntegrityError`** — two simultaneous registrations
     with the same email can both pass validation (race window); the loser's
     DB-constraint violation is converted into the same clean field error
     instead of a 500.
  - `validate()` runs Django's password validators via `validate_password(...,
    user=candidate)` where `candidate` is an *unsaved* User carrying
    email+name — that's what lets the similarity validator compare the
    password against them. Django's `ValidationError` is translated into a
    DRF one keyed under `password`, so the envelope shows
    `details.password = [reasons…]`.
- `LoginSerializer` extends SimpleJWT's serializer to return
  **`{user: …, tokens: {access, refresh}}`** instead of bare tokens — the
  frontend gets the user object in the same round-trip (no immediate `/me/`
  call), and login/register responses share one shape.

**`views.py`** — five endpoints under `/api/v1/auth/`:

| Endpoint | Behavior | Key decisions |
|---|---|---|
| `POST register/` | validate → create → issue tokens → 201 `{user, tokens}` | **Auto-login on register** (consumer-product UX: no "now sign in" bounce). Throttle scope `auth` |
| `POST login/` | SimpleJWT pair view with the custom serializer | Wrong password and unknown email return the *same* `no_active_account` 401 — no account-existence oracle |
| `POST refresh/` | new access + **new refresh** (rotation) | Stock SimpleJWT view; throttled |
| `POST logout/` | blacklist the posted refresh token → 204 | **`AllowAny` + idempotent**: logout must work with an expired access token, and re-logout/garbage input still 204s — a logout that can *fail* traps users. Security holds because blacklisting requires possessing the refresh token itself |
| `GET me/` | current user's profile | The default `IsAuthenticated` applies; powers the frontend session restore |

**`admin.py`** — Django's stock `UserAdmin` assumes `username`; every
fieldset/ordering/search reference is remapped to email/full_name so staff can
manage students in the admin from day one.

### 4.12 Migrations

`accounts/0001_initial.py` — generated with `makemigrations`, committed (as
all migrations are: they are code, run identically everywhere). First `migrate`
also created Django's built-ins plus SimpleJWT's two blacklist tables
(`token_blacklist_outstandingtoken` — every refresh token issued;
`token_blacklist_blacklistedtoken` — the revoked ones).

### 4.13 `.env` / `.env.example`

`.env` (git-ignored) holds the real local values including a **generated**
50-char `DJANGO_SECRET_KEY`; `.env.example` (committed) documents every
variable with a placeholder key and the command to generate a real one.
Variables: settings module, secret key, debug flag, `DATABASE_URL`,
`REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, allowed hosts,
CORS origins — plus `ANTHROPIC_API_KEY=` reserved (empty) so M2 has an obvious
slot waiting.

### 4.14 The test suite (34 tests) — what each file proves

`conftest.py` fixtures: `api_client` (DRF test client), `user` (a saved
student), `auth_client` (client pre-armed with a real JWT for that user).

| File | Proves |
|---|---|
| `common/tests/test_health.py` | Health returns 200 + both checks true (i.e. Postgres and Redis really are wired); endpoint needs no auth |
| `common/tests/test_error_envelope.py` | The envelope contract: 401 unauthenticated, 401 garbage token (`token_not_valid`), **404 unknown route** (Django-level handler), 405 wrong method, 400 malformed JSON (`parse_error`), and a **simulated crashing view returns a 500 envelope** — every error path speaks the same shape |
| `common/tests/test_cors.py` | Allowed origin gets `Access-Control-Allow-Origin`; preflight OPTIONS is answered with methods/headers; disallowed origin gets **no** CORS headers |
| `common/tests/test_tasks.py` | Both demo tasks are registered on the project's Celery app (autodiscovery works) and round-trip eagerly |
| `common/tests/test_seed_dev.py` | Seed creates admin + student with the right flags; running twice duplicates nothing; refuses to run with `DEBUG=False` unless `--force` |
| `accounts/tests/test_registration.py` | Success returns user+tokens and the stored password is hashed; email lowercasing; duplicate (exact *and* case-variant) → field error; **each password rule** (short/common/numeric) → `details.password`; missing fields listed |
| `accounts/tests/test_login_logout.py` | Login returns `{user, tokens}`; wrong password / unknown email / inactive account all → 401 envelope; **refresh rotation** (new refresh, old one blacklisted, replay rejected); logout blacklists; logout is idempotent |
| `accounts/tests/test_me.py` | Exact profile shape with auth; 401 envelope without |

Two real issues surfaced *during* the build and were fixed:

1. The crash-test view initially returned **401 instead of 500** — because
   secure-by-default permissions rejected the anonymous request before the
   simulated bug could run. That's the safety default doing its job; the test
   view now opts out with `AllowAny` (the fix is in the test, not the policy).
2. PyJWT warned the test `SECRET_KEY` was under 32 bytes for HMAC-SHA256 —
   the test key was lengthened.

---

## 5. Frontend, file by file

### 5.1 `package.json`

**Runtime dependencies:**

| Package | Why |
|---|---|
| `react` / `react-dom` 19 | The UI library |
| `react-router` 7 | Client-side routing. v7 consolidated into the `react-router` package (`react-router-dom` is now just an alias) |
| `@tanstack/react-query` 5 | Server-state manager: caching, deduplication, retries, invalidation. In M0 it powers session restore (`/auth/me/`); from M3 on it manages portfolio/run data. The roadmap names it explicitly |
| `axios` | HTTP client. Chosen over `fetch` for one concrete reason: **interceptors**, which make transparent JWT refresh-and-retry clean to implement (§5.3) |

**Dev dependencies:** TypeScript ~5.8, Vite 6 (dev server + bundler),
`@vitejs/plugin-react` (JSX + fast refresh), Vitest 3 + jsdom +
Testing Library (jest-dom matchers, user-event) for tests, ESLint 9
(flat config) + typescript-eslint + react-hooks/react-refresh plugins +
`eslint-config-prettier` (disables rules that fight the formatter), Prettier.

**Scripts:** `dev`, `build` = **`tsc -b && vite build`** (full strict
type-check *then* bundle — type errors fail CI), `lint` with
`--max-warnings 0` (warnings are errors in CI), `format`/`format:check`,
`test` (`vitest run`) / `test:watch`.

### 5.2 Config files

- **`vite.config.ts`** — React plugin; port 5173 pinned (CORS + backend
  settings reference it); a `test` block configures Vitest right inside the
  Vite config (environment `jsdom` — browser-like DOM in Node; `globals: true`
  so `test/expect` need no imports; a setup file — §5.8).
- **`tsconfig.json` (+ app + node)** — the standard Vite three-file split:
  browser code (`src/`) and Node-context code (`vite.config.ts`) compile with
  different libs/targets, joined by project references. Strictness maxed:
  `strict`, `noUnusedLocals/Parameters`, `noFallthroughCasesInSwitch`,
  `verbatimModuleSyntax` (type imports must say `import type` — keeps bundling
  honest).
- **`eslint.config.js`** — flat config (ESLint 9's format): JS recommended +
  TypeScript recommended + `react-hooks` rules (catches missing deps in
  `useEffect` — real-bug territory) + `react-refresh` rule (files exporting
  components must export *only* components, or hot-reload breaks — this rule
  shaped the auth module layout, §5.4) + prettier-compat last.
- **`.prettierrc.json`** — 100-char width to match ruff on the backend; double
  quotes; trailing commas.

### 5.3 The API layer (`src/api/`)

**`types.ts`** — TypeScript mirrors of the backend contracts: `User`,
`AuthTokens`, `AuthResponse` (`{user, tokens}` — the shape both register and
login return), and `ErrorEnvelope` (`{code, message, details}`). One file, so
if the backend contract ever changes there is exactly one place to update.

**`client.ts`** — the single axios instance everything uses. Walkthrough:

- `API_BASE_URL` from `VITE_API_BASE_URL`, defaulting to
  `http://localhost:8000/api/v1` — zero-config dev.
- **Request interceptor:** attaches `Authorization: Bearer <access>` to every
  request *except* the auth-free endpoints (login/register/refresh — sending a
  stale token to those could only cause confusion).
- **Response interceptor — the refresh dance.** On a 401 (and only for
  non-auth-free endpoints, and only once per request via a `_retried` flag):
  1. Start **one** refresh call (`refreshInFlight` promise is shared — if five
     requests 401 simultaneously, they all await the *same* refresh instead of
     firing five).
  2. Refresh succeeded → save rotated tokens, re-issue the original request.
  3. Refresh failed → clear tokens, dispatch a `auth:session-expired` window
     event (the AuthProvider listens and flips to logged-out — the UI reacts
     through React state, no hard `window.location` yank), and surface the
     error.
  - The refresh call itself uses **raw axios**, not this instance — otherwise
    a failing refresh would trigger the interceptor recursively.
- **`ApiError`** — every failure is normalized into one typed error carrying
  `code`, `message`, `details`, `status`, with a `fieldError("email")` helper
  the forms use to print per-field messages. UI code never touches axios
  internals; if axios were ever swapped out, only this file changes.
  Non-envelope failures map to `http_error` / `network_error` /
  `unknown_error` with human-readable messages.

**`auth.ts`** — typed wrappers for the five auth endpoints. `login`/`register`
persist tokens on success; `logout` posts the refresh token for blacklisting
but clears local tokens **in a `finally`** — even if the server call fails,
the user is locally logged out (a logout that can fail traps users).

### 5.4 Auth state (`src/auth/`)

**`tokens.ts`** — the only module that touches `localStorage`
(keys `re.auth.access` / `re.auth.refresh`). The file's docstring states the
accepted v1 tradeoff explicitly: localStorage is XSS-readable; httpOnly-cookie
sessions are the hardening-milestone upgrade path. Everything else calls
`getAccessToken()/saveTokens()/clearTokens()/hasTokens()` — swapping the
storage mechanism later touches one file.

**`context.ts` / `AuthProvider.tsx` / `useAuth.ts`** — three files rather than
one because of the react-refresh rule (a file exporting a component must
export only components); it also keeps a clean dependency direction:
`context.ts` (types + context object) ← consumed by both the provider and the
hook.

The provider's design:
- `sessionPresent` (React state, initialized from `hasTokens()`) = "tokens
  exist locally"; the **`/auth/me/` query proves them**. TanStack Query runs
  `fetchMe` only when `sessionPresent` (the `enabled` flag), caches the user
  under `["auth","me"]`, no retry (a 401 means *not logged in*, retrying is
  noise), 5-minute staleness.
- Page reload → tokens in storage → me-query fires → user restored (through
  the interceptor, an expired access token transparently refreshes).
- `login`/`register` → call the API, **prime the query cache** with the
  returned user (`setQueryData`) — no second network call — and flip
  `sessionPresent`.
- `logout` → blacklist + clear tokens + **`queryClient.clear()`** (evict all
  cached data — the next student on this machine must never see the previous
  student's cached portfolio).
- Listens for the client's `auth:session-expired` event → flips state →
  guards redirect. UI-through-state, not location hacks.
- `useAuth()` throws if used outside the provider — misuse fails loudly in
  development, not silently at runtime.

**`guards.tsx`** — `RequireAuth` (loader while restoring → `/login` with the
original path in router state → children) and `RedirectIfAuthed` (the inverse,
for login/register pages). Route protection is declarative in the route table.

### 5.5 Shell and routing

**`main.tsx`** — React 19 root, `StrictMode` (dev-mode double-render that
flushes out side-effect bugs early), imports the global stylesheet.

**`App.tsx`** — providers outermost (QueryClient → AuthProvider → Router),
then the route table:

| Path | Page | Guard |
|---|---|---|
| `/` | redirect → `/dashboard` | — |
| `/login`, `/register` | auth pages | `RedirectIfAuthed` |
| `/dashboard`, `/portfolio`, `/runs` | app pages inside `AppLayout` | `RequireAuth` (wraps the layout route — guard once, covers all children) |
| `*` | NotFound | — |

The QueryClient sets `retry: 1` and `refetchOnWindowFocus: false` (focus
refetching is great for dashboards, disorienting during form-heavy flows;
revisit when list pages arrive).

**`components/AppLayout.tsx`** — the authenticated shell: brand, sidebar
`NavLink`s (Dashboard / My Portfolio / Resume Runs — active state styled), a
user chip (name + email from context), Sign out (calls `logout`, then
navigates to `/login`). Content renders via `<Outlet/>`. Collapses to a top
bar under 760px.

### 5.6 Pages

- **Login** — email+password, envelope message shown in an alert on failure,
  navigates to the originally-requested path (from router state) on success.
- **Register** — full name, email, password, confirm password. Confirm-match
  is checked client-side (the backend has no `confirm` field — pure UX
  affordance). Backend `validation_error` envelopes are unpacked into
  **per-field errors** via `ApiError.fieldError`; other codes show as a banner.
  Success = auto-logged-in (tokens came back with the response) → dashboard.
- **Dashboard** — greets by first name; three cards honestly labeled with the
  milestone that activates them ("Arrives in Milestone 4/3") — placeholders
  that tell the truth about the roadmap.
- **Portfolio / Runs** — headed empty-states naming their milestones (M3, M4/M10).
- **NotFound** — link back into the app.

### 5.7 `styles/global.css`

Hand-written CSS (~450 lines), no framework. Reasoning: M0's UI surface is
small; a framework (Tailwind/MUI) is a heavy dependency to adopt for two forms
and a sidebar, and the choice deserves to be made when the heavy UI milestones
(M6/M7 dashboards) arrive. Structure: **design tokens** as CSS variables at
the top (palette, radius, shadow, font stack) — everything else consumes
tokens, so a rebrand is a variable edit; then buttons, forms, alerts, auth
card, app shell (CSS grid sidebar), page cards/badges/empty-states, spinner,
and one mobile breakpoint.

### 5.8 Frontend tests (7 tests)

**`test/setup.ts`** — registers jest-dom matchers, cleans the DOM and
`localStorage` after every test (no cross-test bleed).
**`test/utils.tsx`** — `renderWithProviders`: real QueryClient (retry off) +
real AuthProvider + `MemoryRouter` — components under test run inside the
true provider stack.

Mocking strategy: **`vi.mock` the `api/auth` module** — the seam between UI
and network. The real backend behavior is already proven by 34 backend tests
and the live E2E; frontend tests only need to verify the UI reacts correctly
to success/failure, so a full network-mocking layer (MSW) would add
infrastructure without adding proof. (MSW becomes worth it when many
data-fetching pages exist — a later-milestone call.)

| Test | Proves |
|---|---|
| `LoginPage` renders | form fields + submit present |
| `LoginPage` success | calls the API with typed credentials, lands on `/dashboard` (real navigation through the real provider) |
| `LoginPage` failure | the backend envelope's `message` is shown to the user |
| `RegisterPage` mismatch | confirm-password is caught client-side; the API is **not** called |
| `guards` ×3 | no session → redirected to login; session restores → protected content renders; authed user visiting `/login` → bounced to dashboard |

---

## 6. CI pipeline (`.github/workflows/ci.yml`)

Triggers: every push to `main` + every pull request. A `concurrency` group
cancels superseded runs of the same branch (no wasted minutes).

**Job 1 — backend.** Spins up **service containers** `postgres:16` and
`redis:8` (the same versions as the local machine and the compose file — dev,
CI, and later prod all test against the same infrastructure), with
healthchecks so steps wait until they're ready. Then: `astral-sh/setup-uv`
(with cache keyed on `uv.lock`) → **`uv sync --frozen`** (install *exactly*
the lockfile — CI fails if `pyproject.toml` and `uv.lock` drift apart) →
`ruff check` → `ruff format --check` → `pytest` (34 tests, against the real
Postgres + Redis services). Config (DB URL, Redis URLs, a CI-only secret key)
comes from env vars — exactly how production will be configured.

**Job 2 — frontend.** `setup-node` 22 with npm cache → **`npm ci`** (clean
install from the lockfile, never resolves anew) → `eslint --max-warnings 0` →
`prettier --check` → `vitest run` → **`npm run build`** (the full `tsc -b`
strict type-check + production bundle — type errors and unbuildable code both
fail CI).

The two jobs run in parallel; both must pass. `make lint` and `make test`
run the identical commands locally, so "green locally" and "green in CI" mean
the same thing.

---

## 7. What was verified live

Beyond the test suites, the finished milestone was exercised end-to-end
against the running stack (Django :8000, Celery worker, Vite :5173, real
Postgres + Redis):

- `GET /api/v1/health/` → `{"status":"ok","checks":{"database":true,"redis":true}}`
- Register (mixed-case email) → 201, `{user, tokens}`, email stored lowercase
- Duplicate register → 400 envelope, `details.email`
- Weak password → 400 envelope listing all three violated rules
- `GET /auth/me/` with token → profile; without → 401 `not_authenticated` envelope
- Login (seeded student) → `{user, tokens}`
- Refresh → new access **and** new refresh; replaying the old refresh → 401
  `token_not_valid` ("Token is blacklisted")
- Wrong password → 401 `no_active_account` envelope
- CORS: request with `Origin: http://localhost:5173` → correct
  `Access-Control-Allow-Origin`; preflight OPTIONS → allowed methods/headers
- **Celery round-trip through the real broker**: `ping.delay()` and
  `add.delay(20, 22)` submitted from a Django process, executed by the worker
  (visible in its log), results (`{'pong': True, …}`, `42`) fetched from the
  Redis result backend
- Vite dev server serves the app; Django admin login page answers 200
- The full check suite (what CI runs) passes: ruff clean, format clean,
  34/34 pytest, ESLint zero warnings, Prettier clean, 7/7 vitest, `tsc` +
  production build succeed

---

## 8. Decision record (with alternatives)

| # | Decision | Alternatives considered | Why this one |
|---|---|---|---|
| 1 | User-scoped toolchain under `~/.local`, Postgres/Redis **from source** | Homebrew (blocked: needs sudo password); Docker (not installed); asking for admin access (blocks all progress) | Only path that was executable non-interactively; produces a fully working, removable, documented setup. Compilers were present |
| 2 | **uv** for Python management | pip + venv + pip-tools; poetry | One tool does Python-install + venv + resolve + lockfile; very fast; first-class CI action; lockfile (`uv.lock`) gives reproducible installs |
| 3 | **JWT (SimpleJWT)** with rotation + blacklist | DRF TokenAuth (single static DB token); session auth | The roadmap says "token/JWT". JWT: stateless access verification (no DB hit per request), short-lived access + rotating refresh limits stolen-token damage, blacklist gives real logout, works unchanged for a future mobile client |
| 4 | **Custom User, email login, no username** | Stock `User` (username-based); `AbstractUser` with `username=None` | Must be decided before the first migration (Django hard constraint). Students authenticate by email; `AbstractBaseUser` build-up avoids carrying dead username/first/last fields. Single `full_name` fits Indian naming reality |
| 5 | Auto-login on register (return tokens from `register/`) | Register → redirect to login | One fewer step for every student; response shape shared with login |
| 6 | `{user, tokens}` returned from login | SimpleJWT's bare `{access, refresh}` | Saves an immediate `/me/` round-trip; register and login share one client code path |
| 7 | **Envelope reshapes DRF's response** rather than replacing the handler wholesale | Custom renderer; middleware rewriting bodies | Keeps DRF's status codes, auth headers, and `ATOMIC_REQUESTS` rollback bookkeeping; smallest surface that guarantees the contract |
| 8 | Secure-by-default permissions (`IsAuthenticated` globally) | Per-view permissions only | A forgotten permission on a future endpoint fails *closed* (private), not open. Proved itself during M0's own test-writing |
| 9 | Apps namespaced `apps.*` + extra `common` app | Apps at repo root; utilities inside a domain app | Clean root; cross-cutting code (envelope/health/seed) has a home with no false domain coupling; all 11 roadmap apps pre-registered so paths never move |
| 10 | Settings split base/dev/prod/test; `manage.py`→dev, `wsgi/asgi`→prod defaults | Single settings file + env flags | Standard production pattern; prod re-reads critical values with **no defaults** (fail-loud); a forgotten env on a server can never silently run DEBUG |
| 11 | Postgres 16 | 17 (newer) | Maturity + identical `postgres:16` images across CI/compose; nothing in the roadmap needs 17 features |
| 12 | Celery broker on Redis db0, results db1, health `REDIS_URL` separate | One URL for everything | Each concern independently relocatable later purely via env vars |
| 13 | Tests eager for Celery; real round-trip verified manually + health-checked | Running a worker inside pytest | Determinism and speed in tests; the broker path is still proven (live E2E) and monitored (health endpoint) |
| 14 | **axios** over fetch | fetch + hand-rolled wrapper | The 401→refresh→retry flow with single-flight de-duplication is exactly what interceptors are for; hand-rolling it over fetch is more code to get wrong |
| 15 | TanStack Query for session restore now | Plain `useEffect` fetching | The roadmap mandates the library anyway; using it for `/me/` establishes the pattern (query keys, cache priming, `queryClient.clear()` on logout) the data-heavy milestones will follow |
| 16 | Tokens in localStorage (documented) | httpOnly cookies (+CSRF machinery) | v1 simplicity; single documented seam (`tokens.ts`) to upgrade in the hardening milestone |
| 17 | Hand-written CSS with design tokens | Tailwind; component library | Tiny UI surface in M0; defer the framework decision to the heavy-UI milestones; tokens make restyling cheap meanwhile |
| 18 | `vi.mock` at the API-module seam in frontend tests | MSW (network-level mocking) | UI tests verify UI reactions; the contract itself is covered by 34 backend tests + live E2E. MSW's cost buys nothing yet |
| 19 | ESLint `--max-warnings 0`, `tsc` in the build, `--frozen`/`npm ci` in CI | Softer settings | Drift dies at the PR: warnings, type errors, and lockfile mismatches are all hard failures |
| 20 | Seed command guarded by DEBUG + idempotent | Fixture JSON files (`loaddata`) | A command composes across milestones (M1 templates, M3 items append here), can guard itself, and prints what it did |

---

## 9. Known tradeoffs and when they get fixed

| Tradeoff (accepted now) | Where it's addressed |
|---|---|
| JWTs in localStorage (XSS-readable) | Hardening pass — httpOnly cookie sessions (M11 backlog) |
| Unknown-route 404s show Django's HTML debug page **in dev** (`DEBUG=True`) | Nothing to fix — envelope path is active whenever `DEBUG=False` (asserted by tests); the debug page is a dev feature |
| Throttle rates are coarse global defaults | Real rate-limit/security pass in M11 |
| No structured/JSON logging, no error tracking | Observability work in M11 (Sentry, run-id logging) |
| App itself not Dockerized (only dev services have a compose file) | Deployment work in M11 |
| `CompanyIntel`/assessment/course integrations absent | Stubs land in M5 by design |
| Frontend has no MSW/network-level tests | Reconsider when data-heavy pages arrive (M3+) |
| HSTS at 30 days | Raise after the domain/TLS setup is proven (M11) |

---

## 10. Quick command reference

```bash
make services-up          # start local Postgres + Redis
make bootstrap            # uv sync + npm install (+ .env creation)
make migrate && make seed # schema + demo accounts
make be-run               # Django API      → http://localhost:8000
make worker               # Celery worker   (separate terminal)
make fe-run               # React frontend  → http://localhost:5173

make test                 # 34 backend + 7 frontend tests
make lint                 # exactly what CI runs
make fmt                  # auto-format both stacks
make help                 # everything else
```

Seeded logins: `student@example.com` / `admin@example.com`, password
`NxtWave#Dev2026`. API docs (dev): http://localhost:8000/api/v1/docs/.
