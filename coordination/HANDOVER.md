# HANDOVER

Last updated: 2026-12-11

## What was done this session
- Analysed the GitIngest snapshot (backend, migrations, repos, routers, security, test harness, frontend core, focus timer, deploy config).
- Created `CLAUDE.md` and `coordination/*` (this folder).
- No application code was modified. Nothing was run (no repo checkout, no database access).

## Update: TASK 02 implemented (2026-12-11), needs a browser check
Sidebar theme control, frontend only. First built as a 3-position slider (D-015 to D-018), then revised the same day to a small Light/Dark switch with animation (D-019). Files: `lib/theme.ts`, `lib/hooks.ts`,
`lib/theme.test.ts`, `components/theme-slider.tsx`, `components/app-shell.tsx`, both `run_e2e.py`. FIRST: apply on top of
TASK 01, run `npm run typecheck && npm test && npm run build`, then `python e2e/run_e2e.py`, then look at the slider in a real browser
(light, dark, desktop, mobile drawer). See `TASK_02_sidebar_theme_slider.md`.

## Update: TASK 01 implemented (2026-12-10), needs verification
The code is written and committed locally (baseline commit rebuilt from the ingest + 4 phase commits). It was only partly verifiable in the sandbox. FIRST: apply it to the real repo, then run the checklist in `TASK_01_...md` under VERIFICATION. Do not deploy before backing up the database (migration 002 deletes planned sessions and drops a column).

## Earlier update: TASK 01 scoped (2026-12-09)
Owner assigned: replace "Plan Session" with "Focus Timer", and said NOT to implement until told. Agent-01 mapped the impact, asked four questions, and recorded the answers and a full plan in `TASK_01_replace_plan_session_with_focus_timer.md`. Read that file before touching sessions, the planner page, the focus timer, or insights. (Superseded by the update above.)

## What the next agent must know
- Live vs legacy code split: see `CLAUDE.md`. Easy to get wrong, since both stacks sit under `backend/`.
- Do not trust the test suite as-is (CURRENT_STATUS issue 1). Run it first and note what really fails before changing anything.
- Test DB is erased on every test; needs `TEST_DATABASE_URL` marked via `prepare_test_db`.
- Query counts per request are test-enforced; keep them fixed.

## Where to look
- Adding an endpoint: `schemas.py` -> `repos/<area>.py` -> `routers/<area>.py`, then `frontend/src/lib/types.ts` + `hooks.ts`.
- Schema change: new `backend/migrations/NNN_*.sql`.
- Frontend pages: `frontend/src/pages/`; shared UI: `components/` and `components/ui/`.

## Blockers / questions for the owner
- Delete the legacy layer and stale tests, or keep it for coursework? (D-008)
- Is there a root `.env.example`, `.gitignore`, or CI that the ingest left out?
