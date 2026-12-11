# CURRENT STATUS

Last updated: 2026-12-11

## State
- Live app: FastAPI + Neon backend and React frontend are complete for the README feature list; focus timer recently added (patches 0001/0002 already applied).
- Schema: one migration (`001_initial.sql`).
- No code has been changed by Agent-01. Only these coordination files were added.

## In progress
- TASK 01: Replace "Plan Session" with "Focus Timer". State: IMPLEMENTED in local commits, NOT YET TESTED against the real suites and NOT DEPLOYED. What was built, what was verified in the sandbox, and exactly what still must be run are in `coordination/TASK_01_replace_plan_session_with_focus_timer.md` (sections WHAT WAS BUILT, VERIFICATION, DEPLOY / SAFETY).

- TASK 02: Sidebar Light/Dark switch (small, animated; System only on the Settings page). State: IMPLEMENTED on branch `task-02-theme-slider`, typecheck, unit tests and build pass, NOT YET run in a real browser or in `e2e/run_e2e.py`. Details and what to check: `TASK_02_sidebar_theme_slider.md`. Frontend only, no migration.

## Open issues (found in review, unverified by running anything)
1. Stale tests: `test_api.py` (SQLite-era `Settings(database_path=...)`), `test_frontend.py` (imports missing `FRONTEND_DIR`), `test_inspector.py`, and about 15 modules importing legacy layers (SQLite `test_db.py`, `test_task_repository.py`, etc.). `unittest discover` will likely fail or error. Confirm by running.
2. Legacy dead code in backend and `frontend/app.js` / `style.css` (see CLAUDE.md). Decision pending (DECISIONS D-008).
3. Root `.env.example`, `.gitignore`, CI and Render config were absent from the ingest. They may exist in the repo.
4. `/export` filename uses the server date, not the user's.
5. Soft-deleted tasks are purged only when another task is deleted.
6. `frontend/package.json` has a stray `"build": "^0.1.4"` dependency, which looks accidental.
7. Stray `.patch` files in `frontend/`.
8. `vercel.json` hardcodes the Render host.

## Known product limitations
No password reset, no sharing, no recurring items, per-process login throttle, no time-zone conversion for session times.

## Next suggested
Run the checks listed under VERIFICATION in TASK_01, fix any failures, then deploy in the documented order (Neon backup branch, migrate, backend, frontend). D-008 (legacy cleanup) is still undecided and is NOT part of TASK 01.
