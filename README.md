# Study Planner

A study planner for students: tasks, a focus timer, subjects, a calendar and progress analytics, in one web app.

- **Backend:** Python, FastAPI, PostgreSQL (Neon) through psycopg 3, plain SQL (no ORM)
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Radix UI primitives (shadcn/ui style), Lucide icons, Recharts, TanStack Query
- **No paid services required.** The free Neon plan and free hosting tiers are enough to run it.

## Features

| Area | What it does |
|---|---|
| Dashboard | Greeting, today's tasks and focus sessions, upcoming and overdue deadlines, weekly study chart, subject progress, day streak, daily goal progress |
| Tasks | Create, edit, delete (with Undo), complete; description, priority, category, due date, subject; search, filters, sorting, grouping by due date |
| Focus timer | Start a timer (optionally for a subject and objective), pause and resume it, finish it to log the time as a focus session. The Focus page shows day and week views of logged sessions with goal progress. The timer survives reloads and syncs between tabs; time under 5 minutes is not logged |
| Calendar | Month and week views showing task deadlines and logged focus sessions, a day panel for adding tasks, upcoming deadlines |
| Subjects | Colour-coded subjects with description; per-subject tasks, focus sessions, study time and progress |
| Analytics | 7, 30 or 90 day range: tasks completed, study time, completion rate, on-time rate, charts by day and by subject |
| Settings | Display name, light/dark/system theme, week start, daily goal, default focus length, change password, export all data as JSON |
| Accounts | Register and log in; every user sees only their own data |

## Setup

You need Python 3.11 or newer and a [Neon](https://neon.com) project. Node.js 20+ is only needed to change the frontend (the built frontend is included).

### 1. Create two Neon branches

In the Neon console open your project, choose **Branches** in the sidebar, then **New branch**. Create two branches from your default branch (named `production` if you created the project in the Console, `main` otherwise):

- **`dev`**: what you run the app on.
- **`test`**: used only by the automated tests, which erase it.

For both branches leave **Current data** selected, and **untick "Automatically delete branch after"**. The Console ticks it by default (1 day), which would delete the branch for you. Create them while the default branch is still empty (keep it empty until deployment), so both start with no data.

A new branch starts with the same database role and password as its parent. If you want each branch to have its own password, open the branch, go to **Roles**, choose **Reset password**, and copy the new connection string afterwards.

### 2. Get the connection strings

Click **Connect** in the Console nav. In the **Connect to your branch** modal choose the branch, database and role, then copy the plain connection string (it starts with `postgresql://`, not `psql ...`, and has no quotes). The **Connection pooling** toggle decides which kind you get:

- **Pooled** (toggle on, the default; the host name contains `-pooler`): used by the running app.
- **Direct** (toggle off; no `-pooler`): used by migrations and the tests.

If the password appears as asterisks, use the copy button instead of selecting the text. Do this once for `dev` (both kinds) and once for `test` (direct).

### 3. Create your `.env`

```powershell
copy .env.example .env
```

Open `.env` in an editor and fill in:

| Variable | Value |
|---|---|
| `DATABASE_URL` | `dev` branch, **pooled** string |
| `DIRECT_DATABASE_URL` | `dev` branch, **direct** string |
| `TEST_DATABASE_URL` | `test` branch, **direct** string |

`.env` is ignored by git. **Never commit it or paste it into chat, issues or screenshots**: the connection strings contain your database password. If one is exposed, reset the role password in the Neon console and update `.env`.

### 4. Install, check, migrate, run

```powershell
python -m venv .venv
.venv\Scripts\activate                 # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m backend.check_db             # tests both connections; prints host names only
python -m backend.migrate              # creates the tables (safe to run again any time)
python -m uvicorn backend.main:create_app --factory --port 8000
```

Open <http://127.0.0.1:8000>. API docs (development only): <http://127.0.0.1:8000/api/docs>.

`check_db` also shows how long a round trip takes. If the first connection is slow, that is Neon waking a sleeping database; it suspends after a few minutes without use.

### If something goes wrong

| What you see | Likely cause and fix |
|---|---|
| `DATABASE_URL is not set` | `.env` is missing, in the wrong folder (it belongs next to `requirements.txt`), or Notepad saved it as `.env.txt` (check with `dir .env*`). |
| `must start with postgresql://` | You copied a `psql '...'` command. Paste only the URL. |
| `FAILED: password authentication failed` | The password in `.env` is stale (after a reset) or was copied as asterisks. Copy the string again. |
| `FAILED: ... could not translate host name` or a timeout | A typo in the host name, no internet, or a firewall blocking port 5432. |
| `note: this is a DIRECT Neon URL ...` | The two strings are swapped: `DATABASE_URL` should be the pooled one. |
| `... points at the same database as DATABASE_URL` | `TEST_DATABASE_URL` is the dev string. Use the `test` branch. |
| `this database already holds N user(s)` | The `test` branch was copied from a branch that has users. Delete it and create a new `test` branch from the empty default branch. |
| First connection takes a few seconds | Neon is waking a sleeping database. Normal. |
| A branch disappeared | It was created with auto-delete ticked. Create it again with the box unticked. |

## Migrations

The schema lives in numbered SQL files in `backend/migrations/`. To change the database, add a new file (for example `002_add_something.sql`) and run `python -m backend.migrate`. Never edit a file that has already been applied: the runner records a checksum and refuses to continue if one changed. The app refuses to start while migrations are pending, and tells you which command to run. Migrations use `DIRECT_DATABASE_URL`.

`python -m backend.migrate --status` shows what is applied and what is pending.

## Tests

```powershell
pip install -r requirements-dev.txt
python -m backend.tests.prepare_test_db          # once: migrates and marks your test branch
python -m unittest discover -s backend/tests -t .
cd frontend; npm install; npm test; npm run typecheck
```

The database tests **erase** the database in `TEST_DATABASE_URL` before each test. Three safeguards stop this from touching real data: the URL must differ from `DATABASE_URL` / `DIRECT_DATABASE_URL`, the database must carry a marker table that only `prepare_test_db` creates, and `prepare_test_db` itself refuses a database that already contains users. Without `TEST_DATABASE_URL` the database tests are skipped, not failed.

Optional browser test of every major workflow (needs `pip install playwright`, `playwright install chromium`, a built frontend and the test branch prepared):

```powershell
python e2e/run_e2e.py
```

## Configuration

Set as environment variables or in `.env` (real environment variables win). Only `DATABASE_URL` is required.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | none (required) | Pooled PostgreSQL URL used by the app |
| `DIRECT_DATABASE_URL` | falls back to `DATABASE_URL` | Direct URL used by migrations |
| `TEST_DATABASE_URL` | none | Disposable test database (tests only) |
| `APP_ENV` | `development` | `production` forces Secure cookies and hides `/api/docs` |
| `COOKIE_SECURE` | `false` (`true` in production) | Send the session cookie over HTTPS only |
| `CORS_ALLOWED_ORIGINS` | empty (CORS off) | Comma-separated exact origins allowed to call the API from another site |
| `ENABLE_DOCS` | `true` (`false` in production) | Serve `/api/docs` |
| `DB_POOL_MIN` / `DB_POOL_MAX` | `0` / `5` | Connections kept in the app's pool |
| `DB_POOL_TIMEOUT` | `10` | Seconds a request waits for a free connection before a 503 |
| `FRONTEND_DIR` | `frontend/dist` | Built frontend to serve (local use) |

The settings object never prints the database URLs, and error messages only ever show the host name.

## Developing the frontend

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies /api to the backend on port 8000
npm run build        # type-checks, then writes frontend/dist (served by the backend locally)
```

## Project structure

```
backend/
  main.py            app factory: pool, security headers, optional CORS, health checks
  config.py          settings from the environment (secret-safe)
  db.py              PostgreSQL connection pool
  migrate.py         migration runner         check_db.py   connection diagnostic
  migrations/        numbered SQL files
  schemas.py         request validation (strict types, rejects characters PostgreSQL cannot store)
  errors.py          one JSON error shape; database outages become HTTP 503
  security.py        password hashing, tokens, login throttling
  repos/             all SQL, one module per area
  routers/           HTTP endpoints (thin: validate, call a repo, return JSON)
  tests/             backend tests (database tests need TEST_DATABASE_URL)
frontend/            React app (src/pages, src/components, src/lib), vercel.json, scripts/
e2e/                 optional browser test
```

## API summary

All routes are under `/api` and use a session cookie. Errors look like
`{"error": {"code": "validation_error", "message": "...", "fields": {"title": "This field is required."}}}`.
Every `/api` response carries `Cache-Control: no-store`.

| Area | Endpoints |
|---|---|
| Account | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `PATCH /settings`, `POST /auth/change-password` |
| Subjects | `GET/POST /subjects`, `GET/PATCH/DELETE /subjects/{id}` |
| Tasks | `GET /tasks` (filters: `q`, `status`, `subject_id`, `priority`, `category`, `due_from`, `due_to`, `sort`, `order`), `POST /tasks`, `GET/PATCH/DELETE /tasks/{id}`, `POST /tasks/{id}/restore` |
| Focus sessions | `GET /sessions` (filters: `date_from`, `date_to`, `subject_id`), `POST /sessions` (one finished timer run: `session_date`, `start_time`, `duration_minutes`, `actual_minutes`, optional `subject_id` and `objective`), `GET/PATCH/DELETE /sessions/{id}` (PATCH can change `subject_id`, `objective`, `actual_minutes`) |
| Insights | `GET /dashboard?today=`, `GET /analytics?days=&today=`, `GET /export` |
| System | `GET /health` (process is up), `GET /health/ready` (database answers) |

The browser sends its own local date as `today`, so "today", "overdue" and streaks follow the user's time zone.

## Design notes

- **Database access.** The app keeps a small pool of connections and lends one to each request. Connections run in autocommit mode, so a read costs one round trip with no extra BEGIN/COMMIT; statements that must succeed or fail together run inside `with conn.transaction():`. If no connection is free in time, or the database is unreachable, the API answers `503` with a clear message.
- **Fixed number of queries per request.** No endpoint makes more queries as you add subjects or tasks (the dashboard and analytics pages make 10, `GET /tasks` makes 2). With a cloud database every query is a network round trip, so this matters; a test enforces it.
- **Neon and idle time.** Neon suspends an idle database after a few minutes and wakes it on the next query (a short delay). The pool closes idle connections after a minute and keeps none open by default, so a quiet app lets the database sleep. Don't add "keep-alive" pings: they would use up the free plan's compute hours.
- **Undo for deletes.** Deleting a task hides it (soft delete) and shows an Undo toast; restoring brings back the same task with the same ID. Hidden tasks are purged after a day.
- **Deleting a subject** keeps its tasks and sessions; they just lose the subject.
- **Dates are stored as ISO text** (`2026-12-05`), which sorts and compares correctly and keeps the API unchanged.
- **Security.** Passwords are hashed with PBKDF2-HMAC-SHA256 and a per-user salt; session tokens are random and only their hash is stored; cookies are `HttpOnly` and `SameSite=Lax`; all SQL is parameterised; task text is never inserted as HTML; repeated failed logins are throttled (in memory, per process); a strict Content-Security-Policy is sent.

## Deployment

```
Browser ──► Vercel (React app; forwards /api/*) ──► FastAPI host ──► Neon (pooled URL)
```

The browser only ever talks to the Vercel address. Vercel serves the React app and forwards `/api/*` to the backend, so cookies stay first-party and no CORS is needed. Put the backend in the **same region as the Neon database** (every page makes several queries; distance multiplies the delay).

### Backend (any host that runs Python)

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `python -m uvicorn backend.main:create_app --factory --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips "*"` |
| Health check path | `/api/health` (does not touch the database; `/api/health/ready` does) |
| Environment | `DATABASE_URL` (pooled Neon URL), `APP_ENV=production`, optionally `DB_POOL_MAX` |

- `--proxy-headers --forwarded-allow-ips "*"` makes the app trust the host's HTTPS proxy. Without it, redirects point at `http://` addresses (tested). Use `"*"` only when the app is reachable solely through the host's proxy.
- `APP_ENV=production` forces Secure cookies, turns on the HSTS header and hides `/api/docs`.
- Run `python -m backend.migrate` against the production branch's **direct** URL from your own machine before the first start and after any update that adds a migration (the app refuses to start while migrations are pending).
- The backend also serves `frontend/dist` if that folder exists. For an API-only host, leave the folder out or set `FRONTEND_DIR` to a path that does not exist.

### Frontend (Vercel)

- Import the repository and set **Root Directory** to `frontend`. No environment variables are needed.
- Open `frontend/vercel.json` and replace `REPLACE-WITH-YOUR-BACKEND-HOST` with the backend's host name. The build runs `scripts/check-vercel-config.mjs` first and fails with a clear message if it is still the placeholder.
- To call the backend directly instead (different address, CORS), set `VITE_API_BASE_URL=https://your-backend/api` for the Vercel build, set `CORS_ALLOWED_ORIGINS=https://your-app.vercel.app` on the backend, and add the backend address to `connect-src` in the Content-Security-Policy in `vercel.json`. Browsers increasingly block cookies between unrelated domains, so the rewrite above is the safer choice.

## Known limitations

- No sharing between users and no password reset by email (there is no email service).
- No recurring tasks. Study time can only be logged with the focus timer (no manual entry and no scheduling of future sessions).
- The login throttle is per process and resets on restart.
- Session times are plain local times and are not converted between time zones.
- A running timer lives in the browser (local storage), not on the server, so it can't be seen from another device until it is finished and logged.
