# CLAUDE.md: Studify (study_planner)

Read this first, then `coordination/CURRENT_STATUS.md` and `coordination/HANDOVER.md`.
Record any non-trivial technical choice in `coordination/DECISIONS.md`.

## What it is
Multi-user study planner: tasks, study sessions, subjects, calendar, analytics, focus timer, settings.

## Stack
- Backend: Python 3.11+, FastAPI, psycopg 3 + psycopg-pool, pydantic v2 (strict), plain SQL (no ORM)
- DB: PostgreSQL on Neon (pooled URL for app, direct URL for migrations/tests)
- Frontend: React 19, Vite, TypeScript (strict), Tailwind 4, Radix/shadcn style, TanStack Query, react-router, Recharts, sonner
- Deploy: Vercel (SPA, rewrites `/api/*`) -> FastAPI host (Render) -> Neon

## LIVE vs LEGACY code (important)
Live backend: `backend/main.py`, `routers/`, `repos/`, `schemas.py`, `security.py`, `deps.py`, `errors.py`, `db.py`, `config.py`, `migrate.py`, `migrations/`.
Live frontend: `frontend/src/**` (Focus page: `pages/focus.tsx`, timer: `components/focus.tsx` + `lib/focus.ts`).

Legacy, NOT wired into `main.py`, do not extend: `backend/api/`, `repository/` (SQLite), `services/`, `models/`, `structures/`, `algorithms/`, and `frontend/app.js`, `style.css`, `index.html`-era vanilla UI. Many tests under `backend/tests/` still target this layer and are stale (see CURRENT_STATUS).
Stray files: `frontend/0001-*.patch`, `frontend/0002-*.patch` are already applied.

## Commands
```
python -m backend.check_db
python -m backend.migrate [--status]
python -m uvicorn backend.main:create_app --factory --port 8000
pip install -r requirements-dev.txt
python -m backend.tests.prepare_test_db        # once, marks the test branch
python -m unittest discover -s backend/tests -t .
cd frontend && npm install && npm run dev | npm test | npm run typecheck | npm run build
python e2e/run_e2e.py                           # optional, Playwright
```
Tests ERASE `TEST_DATABASE_URL`. Never point it at dev/prod. Never print or commit `.env`.

## Backend conventions
- Layering: router (validate, call repo, return) -> repo (all SQL). Business rules live in repos.
- Every repo function takes `user_id` and filters by it. There is no row-level security, so this is the only tenant isolation.
- Autocommit connections; use `with conn.transaction():` for multi-statement changes.
- Catch `UniqueViolation`/`ForeignKeyViolation` and raise `AppError`/`invalid(...)` with field messages.
- Error shape: `{"error": {"code", "message", "fields"}}`. Use `AppError`, `invalid`, `not_found`.
- Schemas: strict, `extra="forbid"`; PATCH bodies use `Patch` and `model_dump(exclude_unset=True)`. Text goes through `text(min, max)` (rejects NUL/surrogates).
- Dates/times are ISO text (`YYYY-MM-DD`, `HH:MM`). The client sends `today`; never use server date for user-facing day logic.
- Fixed query count per request (dashboard/analytics = 10, `GET /tasks` = 2). `test_query_counts.py` enforces it. No N+1.
- Dynamic ORDER BY only from whitelists (`ORDERS` in `repos/tasks.py`).
- Migrations: add `NNN_name.sql`; never edit an applied one (checksummed). App refuses to start with pending migrations.
- Never log or print DB URLs; use `redact()`.

## Frontend conventions
- `@/` alias for `src/`. API calls only through `lib/api.ts`; data hooks in `lib/hooks.ts`.
- Mutations go through `useWrite` (invalidates all non-`me` queries). A 401 clears `["me"]`.
- Keep `lib/types.ts` in sync with API responses by hand.
- Task text is never inserted as HTML. CSP is strict (no inline script).
- Focus timer state is in `localStorage` (timestamp-based, per user, synced across tabs). Do not change `STORAGE_KEY` or the stored shape without a graceful fallback in `parseStored`. Sessions are written once, on finish (`POST /api/sessions` needs `actual_minutes`, 5-480).

## Active task
TASK 01 (Plan Session -> Focus Timer): implemented, awaiting verification and deploy; see `coordination/TASK_01_replace_plan_session_with_focus_timer.md`.
Model now: a "session" (table `study_sessions`, route `/api/sessions`) is ONE FINISHED timer run, created by the Focus Timer when the user finishes. There is no planned status and no scheduling. While running, the timer lives only in `localStorage`.

## Rules for agents
- Do not touch legacy code without a decision logged in DECISIONS.md.
- Update CURRENT_STATUS.md and HANDOVER.md at the end of every work session.

## Development Execution Rules

You must follow an incremental development workflow.

### Rule 1: One Task at a Time
- Never attempt to implement an entire feature in one response or development cycle.
- Divide large features into small, independent tasks.
- Work ONLY on the currently approved task.
- Do not start subsequent tasks automatically.

### Rule 2: Mandatory Checkpoints

Follow this sequence:

1. Analyze: Understand the requested feature.
2. Plan: Divide it into small implementation tasks.
3. Wait: Present the plan and wait for approval.
4. Implement: Execute only the approved task.
5. Verify: Test the changes made in that task.
6. Report: Summarize changes and remaining work.
7. Handover: Update coordination/HANDOVER.md.

### Rule 3: Scope Restrictions
- Do not modify unrelated components.
- Do not introduce additional features.
- Do not perform unnecessary refactoring.
- Avoid creating unnecessary files.
- Do not implement future tasks without approval.

### Rule 4: Token Efficiency
- Keep explanations concise.
- Inspect only relevant files.
- Avoid repeatedly analyzing the entire repository.
- Reuse previously established project context.
- Do not generate lengthy documentation unless requested.

### Rule 5: Completion
After completing the approved task, STOP.

Wait for the next instruction.