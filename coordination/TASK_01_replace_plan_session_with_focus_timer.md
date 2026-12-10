# TASK 01: Replace "Plan Session" with "Focus Timer"

Status: IMPLEMENTED (phases P0-P4 committed locally), NOT YET FULLY VERIFIED, NOT DEPLOYED. Owner said "go" on 2026-12-09; assumptions A1-A6 were not overridden. See STATUS LOG and VERIFICATION below.
Owner: Agent-01 (scoping). Opened 2026-12-09.

## Goal (owner's words)
"Replace the feature 'Plan Session' with 'Focus Timer'."

## Starting point
A Focus Timer already exists (patch 0001, applied): start from a planned session or from scratch; logs `actual_minutes`. "Plan Session" is the scheduling feature: a dialog to create a future-dated `study_sessions` row (date, start time, duration, objective, subject) with status `planned` -> `completed`.

## Impact map: frontend (`frontend/src`)
| File | What depends on Plan Session |
|---|---|
| `components/forms.tsx` (about 49 refs) | session dialog (`newSession`/`editSession`), "Plan session" submit label, "Session planned" toast |
| `pages/planner.tsx` | the whole Planner page: day/week views, weekly goal, "Plan session" buttons, `WeekSession` |
| `components/app-shell.tsx` | NAV entry `/planner` + breadcrumb |
| `App.tsx` | `/planner` route |
| `components/new-menu.tsx` | "New" menu entry |
| `pages/calendar.tsx` | session pills, day panel, "Plan session" buttons, legend |
| `pages/dashboard.tsx` | today's sessions, "Plan a session" empty states/buttons |
| `pages/subject-detail.tsx` | upcoming planned sessions list (`status: "planned"`), "Plan session" buttons |
| `pages/subjects.tsx`, `pages/analytics.tsx` | session counts ("N of M sessions done", "No sessions planned") |
| `pages/settings.tsx` | `default_session_minutes` setting (7 refs) |
| `pages/landing.tsx` | marketing copy ("plan sessions") |
| `components/session-card.tsx`, `lib/session-actions.ts` | planned/completed toggle |
| `components/focus.tsx`, `lib/focus.ts` | `startSession(planned session)`; deletes the session if a scratch timer is discarded; "stays in the planner" copy |
| `lib/types.ts`, `lib/hooks.ts` | `StudySession.status`, `sessions_planned`, session hooks |

## Impact map: backend
- `schemas.py`: `SessionIn` (future date, start_time), `SessionPatch.status`
- `repos/sessions.py`: planned/completed logic
- `repos/subjects.py`: `sessions_planned` stat
- `repos/insights.py`: `sessions_planned`/`sessions_completed`, `today_sessions`, streak (completed sessions)
- `migrations/001_initial.sql`: `study_sessions.status CHECK IN ('planned','completed')`, `start_time`, `session_date`
- Tests: `test_sessions_insights.py`, `test_subjects_tasks.py`, `test_query_counts.py`, `test_input_hardening.py`, `e2e/run_e2e.py`, `frontend/e2e/run_e2e.py`
- README: features table, API summary

## Constraints to respect
- Migrations are append-only and checksummed (add `002_*.sql`; never edit `001`).
- Fixed query counts per request (`test_query_counts.py`).
- Existing users have `study_sessions` rows (planned and completed). Analytics, streak, subject stats and the daily goal all read completed sessions, so history must stay correct.
- `frontend/types.ts` is hand-synced with the API.

## OWNER DECISIONS (2026-12-09, all four recommended options chosen)
1. Scheduling: REMOVED entirely. No future-dated sessions, no queue. Study time is only logged by running the Focus Timer.
2. Planner page: REPLACED by a "Focus" page in the same nav slot (timer start, today/week focus history, goal progress).
3. Existing data: keep `completed` rows as focus history; DELETE `planned` rows (via migration).
4. Depth: FULL. UI + API + schema (migration `002`), tests, README.

## ASSUMPTIONS made by Agent-01 (not asked; owner may override)
- A1. Keep table name `study_sessions` and route prefix `/api/sessions` (no rename). Avoids churn. "Focus session" is the UI wording only. Reversible later (D-011).
- A2. The timer no longer creates a DB row when it starts. Timer state lives in `localStorage` (as today) and ONE row is written when the user finishes/logs. Discarding writes nothing, so the delete-on-discard logic in `focus.tsx`/`focus.ts` goes away.
- A3. Calendar keeps showing completed focus sessions as read-only past records (so history stays visible); all "Plan session" buttons go. Easy to drop if the owner prefers.
- A4. `default_session_minutes` setting stays and becomes "default focus length" (copy change only, no schema change).
- A5. No "log time manually" feature is added (out of scope unless requested).
- A6. Subject detail's "upcoming planned sessions" becomes "recent focus sessions" plus a "Start focus" button.

## TARGET DESIGN
Focus session = a finished timer run. Columns after 002: `id, user_id, subject_id, objective, session_date, start_time, duration_minutes (the timer target), actual_minutes NOT NULL (what was logged), created_at`. `status` is dropped.
API (`/api/sessions`):
- `POST` body: `subject_id?, objective, session_date, start_time, duration_minutes, actual_minutes` (all strict, `extra=forbid`). `201`.
- `GET` list/filters: `date_from, date_to, subject_id` (the `status` filter is removed).
- `GET/PATCH/DELETE /{id}`: PATCH may change `subject_id, objective, actual_minutes` only (dates/times of a finished record stay fixed; confirm during build if edits to date are wanted).
- Insights: remove `sessions_planned` from dashboard/analytics/subject stats; keep `sessions_completed` (rename to `sessions` is optional, do it only if the frontend types are updated in the same change). `today_sessions` stays (completed focus runs today).
- Query counts must not grow (dashboard/analytics = 10, `GET /tasks` = 2).

## MIGRATION 002 (`backend/migrations/002_focus_sessions.sql`, never edit afterward)
1. `DELETE FROM study_sessions WHERE status = 'planned';`
2. `UPDATE study_sessions SET actual_minutes = duration_minutes WHERE actual_minutes IS NULL;` (safety; should match 0 rows)
3. `ALTER TABLE study_sessions DROP COLUMN status;` (this also drops its CHECK)
4. `ALTER TABLE study_sessions ALTER COLUMN actual_minutes SET NOT NULL;` plus `CHECK (actual_minutes BETWEEN 1 AND 480)`. First confirm `MIN_LOG_MINUTES`/`MAX_LOG_MINUTES` in `frontend/src/lib/focus.ts` and use the same bounds.
Add a migration test (`test_migrate.py` style): planned rows gone, completed rows intact, column gone.

## DEPLOY / SAFETY (important)
- Backend (Render) and frontend (Vercel) deploy separately; the migration is destructive and old code reads `status`. There WILL be a short window of errors between steps. Acceptable for this app, but do it in this order: (1) create a Neon branch of production as a backup; (2) run `python -m backend.migrate` against the DIRECT URL; (3) deploy backend; (4) deploy frontend. Alternative (expand/contract) is possible but not chosen.
- The app refuses to start with pending migrations, so the backend must not be deployed before step 2.

## IMPLEMENTATION PLAN (phases; each should end green and be committed separately)
P0 Baseline. Run the existing backend and frontend suites and record what fails BEFORE changes (stale legacy tests are known, see D-008). Do not fix unrelated legacy tests in this task.
P1 Backend. Migration 002 + test; `schemas.py` (`SessionIn` gains `actual_minutes`, `SessionPatch` loses `status`/dates); `repos/sessions.py` (remove planned/complete logic); `repos/subjects.py` (drop `sessions_planned`); `repos/insights.py` (drop planned counts, keep streak/minutes); routers; update tests `test_sessions_insights.py`, `test_subjects_tasks.py`, `test_query_counts.py`, `test_input_hardening.py`.
P2 Frontend core. `lib/types.ts` (drop `status`, `sessions_planned`); `lib/hooks.ts` (`SessionInput`, filters); `lib/focus.ts` + `components/focus.tsx` (A2: create-on-finish, remove delete-on-discard and "stays in the planner" copy; update `focus.test.ts`); delete `lib/session-actions.ts` toggle and the planned/completed toggle in `session-card.tsx`.
P3 Frontend screens. New `pages/focus.tsx` replacing `pages/planner.tsx` (route `/focus`, redirect `/planner` -> `/focus`, NAV label/icon, breadcrumb); `forms.tsx` (remove the "Plan session" dialog; keep a small edit dialog for finished sessions); `new-menu.tsx` ("Start focus"); `calendar.tsx`, `dashboard.tsx`, `subject-detail.tsx`, `subjects.tsx`, `analytics.tsx`, `settings.tsx` copy, `landing.tsx` copy.
P4 Docs and e2e. Update `e2e/run_e2e.py` and `frontend/e2e/run_e2e.py`, README (features table, API summary, known limitations), CLAUDE.md, and these coordination files.

## ACCEPTANCE CRITERIA
- No "Plan session"/"planned" wording or buttons remain in the UI (grep `-i "plan"` and review each hit; "planner" in unrelated copy is fine only if intentional).
- Timer can be started from the nav/dashboard/New menu and from a subject; finishing logs one row; discarding logs nothing; reload mid-timer restores it; works across tabs.
- Dashboard minutes, streak, analytics and subject stats are unchanged for existing completed history.
- `POST /api/sessions` without `actual_minutes` is rejected (422); `status` fields are rejected as unknown.
- Migration 002 applies cleanly on a copy of real data and on an empty DB; checksum is recorded.
- `npm run typecheck`, `npm test`, backend tests for touched areas, and the e2e run pass.

## RISKS
- R1. Destructive migration (see DEPLOY). Back up via Neon branch first.
- R2. Users mid-timer during deploy: the stored `localStorage` timer format must stay readable (do not change `STORAGE_KEY`/serialization without a version bump and a graceful discard in `parseStored`).
- R3. Old planned sessions that a user intended to do disappear. Owner accepted this (decision 3).
- R4. Hand-synced `types.ts` can drift from the API; update both in the same commit.

## STATUS LOG
- 2026-12-09: scoping done, decisions recorded, plan written.
- 2026-12-09/10: owner said go. Implemented P1-P4 as planned, in 4 commits on top of a baseline commit rebuilt from the GitIngest snapshot (the real repo was not available, only the ingest). No plan deviations except those under "WHAT WAS BUILT" below.
- Remaining: run the real test suites (see VERIFICATION), review, then deploy in the order given under DEPLOY / SAFETY.

## WHAT WAS BUILT
Backend: `migrations/002_focus_sessions.sql`; `schemas.py` (`SessionIn` requires `actual_minutes`; `SessionPatch` only allows `subject_id`, `objective`, `actual_minutes`); `repos/sessions.py`, `repos/subjects.py`, `repos/insights.py` (no `status`, no `sessions_planned`; minutes = `actual_minutes`); `routers/sessions.py` (no `status` filter; unknown query params are ignored by FastAPI, so an old client sending `status` still gets a list).
Frontend: `lib/focus.ts` (new state: `runId`, `objective`, `subjectId`, `startedTime`; old-format stored timers are dropped); `components/focus.tsx` (timer saves ONE row on finish; discard saves nothing; `StartFocusButton` replaces `FocusStartButton`; `openQuickStart(preset?)` can preselect a subject); `pages/focus.tsx` replaces `pages/planner.tsx` (route `/focus`; `/planner` redirects); `components/session-card.tsx` is now a read-only row (click to edit); `components/forms.tsx` session dialog is now "Edit focus session" (what you worked on, subject, time studied, delete); `lib/session-actions.ts` deleted; calendar, dashboard, subject detail, analytics, settings, landing copy updated; nav item "Planner" -> "Focus".
Tests: backend tests for sessions/insights/subjects/query counts/hardening/schema/migrate/check_db updated, plus a migration data test; `focus.test.ts` updated. e2e scripts (both copies) updated.
Docs: README features table, API summary, limitations.

## VERIFICATION (be honest about gaps)
Done in the build sandbox (no network, no `fastapi`/`psycopg`/`node_modules`):
- Migration 002 applied on a real PostgreSQL 16 with 001 schema + data (completed kept, planned deleted, NULL-actual row backfilled, new CHECK/NOT NULL reject bad inserts, `status` column gone).
- The rewritten SQL (subject stats, streak, daily series, analytics counts) executed against that database.
- New `SessionIn`/`SessionPatch` validated with pydantic (stubbed imports).
- `lib/focus.test.ts`: all 22 tests pass, run with Node type-stripping and a small vitest shim.
- Type check: ran `tsc` 7.0.2 with shims for the uninstalled packages and diffed against the baseline; the error set was identical apart from shim artifacts, and no new unused-import/undefined-name/missing-property errors remain.
NOT run (MUST be run before merge):
1. `python -m unittest discover -s backend/tests -t .` with a prepared `TEST_DATABASE_URL` (API tests, `test_query_counts`, `test_migrate`, `test_check_db`). Expect the known stale legacy tests (D-008) to fail; compare with a baseline run.
2. `cd frontend && npm install && npm run typecheck && npm test && npm run build`.
3. `python e2e/run_e2e.py` (Playwright). The new focus steps are UNTESTED: they fast-forward the timer by editing `localStorage` and dispatching a `storage` event, and assume the confirm dialogs/roles used elsewhere. Fix selectors if they fail.
4. Manual check in a browser: start timer from nav/dashboard/New menu/subject page, pause/resume, reload mid-timer, two tabs, finish (logs 1 row), finish under 5 minutes (offers discard), discard, edit/delete a logged session, calendar pills, `/planner` redirect, dark mode.

## FOLLOW-UPS (not done, out of scope or needs owner)
- Landing page screenshots (`frontend/src/assets/shot-*.webp`) are binary and may still show the old Planner/"Plan session" UI. Recapture.
- `frontend/0001-*.patch` and `0002-*.patch` are stray and already applied; delete when convenient.
- Settings section title "Profile and planning" and the word "planner" in marketing copy were left on purpose (the product is still a study planner).
- Legacy layer and stale tests (D-008) untouched.
- Optional: rename table/route to `focus_sessions` later (D-011), manual time entry (A5).
