# Study Planner

A study planner for students: tasks, study sessions, subjects, a calendar and progress analytics, in one web app.

- **Backend:** Python, FastAPI, SQLite (standard `sqlite3`, no ORM)
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Radix UI primitives (shadcn/ui style), Lucide icons, Recharts, TanStack Query
- **No paid services.** Everything runs locally; data lives in one SQLite file.

## Features

| Area | What it does |
|---|---|
| Dashboard | Greeting, today's tasks and sessions, upcoming and overdue deadlines, weekly study chart, subject progress, day streak, daily goal progress |
| Tasks | Create, edit, delete (with Undo), complete; description, priority, category, due date, subject; search, filters, sorting, grouping by due date |
| Study planner | Plan sessions with subject, objective, date, time and duration; mark complete; day and week views with weekly goal progress |
| Calendar | Month and week views showing task deadlines and sessions, a day panel for adding items, upcoming deadlines |
| Subjects | Colour-coded subjects with description; per-subject tasks, sessions, study time and progress |
| Analytics | 7, 30 or 90 day range: tasks completed, study time, completion rate, on-time rate, charts by day and by subject |
| Settings | Display name, light/dark/system theme, week start, daily goal, default session length, change password, export all data as JSON |
| Accounts | Register and log in; every user sees only their own data |

## Quick start (no Node.js needed)

The built frontend is included in `frontend/dist`, so Python is enough.

```powershell
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn backend.main:create_app --factory --port 8000
```

Open <http://127.0.0.1:8000>, create an account and start planning.
Interactive API docs: <http://127.0.0.1:8000/api/docs>.

Requires Python 3.11 or newer. The database is created automatically at `data/planner.db`.

## Developing the frontend

Needs Node.js 20 or newer.

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies /api to the backend on port 8000
```

Run the backend in a second terminal with the command above. After changing the frontend, rebuild what the backend serves:

```powershell
npm run build        # type-checks, then writes frontend/dist
```

## Tests

```powershell
pip install -r requirements-dev.txt
python -m unittest discover -s backend/tests -t .      # backend: API, security, data rules
cd frontend && npm test                                  # frontend: date and calendar logic
cd frontend && npm run typecheck
```

The backend suite includes a test that starts a real server and sends concurrent requests.

Optional browser test of every major workflow (needs `pip install playwright` and `playwright install chromium`, plus a built frontend):

```powershell
python e2e/run_e2e.py
```

## Configuration

Environment variables, all optional:

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_PATH` | `data/planner.db` | SQLite file location |
| `COOKIE_SECURE` | `false` | Set to `true` when the site is served over HTTPS |
| `FRONTEND_DIR` | `frontend/dist` | Folder with the built frontend |

PowerShell example: `$env:COOKIE_SECURE = "true"; python -m uvicorn ...`

## Project structure

```
backend/
  main.py            app factory, security headers, serves the built frontend
  config.py db.py    settings, SQLite schema and connections
  schemas.py         request validation (Pydantic, strict types)
  errors.py          one JSON error shape for the whole API
  security.py        password hashing, tokens, login throttling
  repos/             all SQL, one module per area (users, subjects, tasks, sessions, insights)
  routers/           HTTP endpoints, thin: validate, call a repo, return JSON
  tests/             92 backend tests
frontend/
  src/pages/         one file per screen
  src/components/    shared UI (task list, forms, charts, app shell, ui primitives)
  src/lib/           API client, data hooks, date utilities, theme
e2e/                 optional browser test
```

## API summary

All routes are under `/api` and use a session cookie. Errors look like
`{"error": {"code": "validation_error", "message": "...", "fields": {"title": "This field is required."}}}`.

| Area | Endpoints |
|---|---|
| Account | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `PATCH /settings`, `POST /auth/change-password` |
| Subjects | `GET/POST /subjects`, `GET/PATCH/DELETE /subjects/{id}` |
| Tasks | `GET /tasks` (filters: `q`, `status`, `subject_id`, `priority`, `category`, `due_from`, `due_to`, `sort`, `order`), `POST /tasks`, `GET/PATCH/DELETE /tasks/{id}`, `POST /tasks/{id}/restore` |
| Sessions | `GET /sessions` (filters: `date_from`, `date_to`, `subject_id`, `status`), `POST /sessions`, `GET/PATCH/DELETE /sessions/{id}` |
| Insights | `GET /dashboard?today=`, `GET /analytics?days=&today=`, `GET /export` |

The browser sends its own local date as `today`, so "today", "overdue" and streaks follow the user's time zone, not the server's.

## Design notes

- **Simple by choice.** Sorting, filtering and search are done by SQL. Nothing is cached in server memory, so the app has no state to lose on restart and can run with any number of workers.
- **Undo for deletes.** Deleting a task hides it (soft delete) and shows an Undo toast; restoring brings back the same task with the same ID. Hidden tasks are purged after a day.
- **Deleting a subject** keeps its tasks and sessions; they just lose the subject.
- **Security.** Passwords are hashed with PBKDF2-HMAC-SHA256 and a per-user salt; session tokens are random and only their hash is stored; cookies are `HttpOnly` and `SameSite=Lax`; all SQL is parameterised; task text is never inserted as HTML; repeated failed logins are throttled; a strict Content-Security-Policy is sent.

## Deploying

The app is one process serving both the API and the built frontend. Whatever host you choose must:

1. run `python -m uvicorn backend.main:create_app --factory --host 0.0.0.0 --port <port>`;
2. keep the SQLite file on **persistent storage** (many free hosts reset their disk on every restart, which would delete all data);
3. serve over HTTPS and set `COOKIE_SECURE=true`.

If the build runs on the host, use `cd frontend && npm install && npm run build`; otherwise the committed `frontend/dist` is used.

## Moving from the earlier data-structures version

The earlier version (hand-built array, linked list, hash table, stack, merge sort and binary search) was replaced because nothing in a real product needs them. Tag the old commit before copying this project over it:

```
git tag dsa-version
```

The new database file is separate (`data/planner.db`); the old `study_planner.db` is not compatible and can be deleted.

## Known limitations

- No sharing between users and no password reset by email (there is no email service).
- Sessions and tasks are not recurring.
- Session times are plain local times and are not converted between time zones.
