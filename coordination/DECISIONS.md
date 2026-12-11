# DECISIONS

Format: ID, status, decision, reason. Append new entries; do not rewrite history.
D-001 to D-007 were inferred by Agent-01 from README and code comments, not from a decision log.

- D-001 [in force] Plain SQL with psycopg, no ORM. Fixed, reviewable query counts.
- D-002 [in force] Dates/timestamps stored as ISO text. Sorts and compares as strings; carried over from the SQLite era.
- D-003 [in force] Autocommit connections, explicit `conn.transaction()` where needed. One round trip per read on a cloud DB.
- D-004 [in force] Fixed number of queries per request, enforced by `test_query_counts.py`.
- D-005 [in force] Soft-delete tasks (`deleted_at`) to support Undo; restore keeps the same ID; purge after 1 day.
- D-006 [in force] No keep-alive pings; pool min=0 so Neon can sleep (free plan compute hours).
- D-007 [in force] Frontend served via Vercel rewrite of `/api/*` to the backend, so cookies stay first-party and CORS stays off. Cross-origin is optional via `VITE_API_BASE_URL` + `CORS_ALLOWED_ORIGINS`.
- D-009 [DECIDED by owner 2026-12-09] "Plan Session" scheduling is removed entirely; the Focus Timer is the only way to log study time. Planner page becomes a Focus page. Existing completed sessions are kept as history; planned ones are deleted by migration 002. Scope is full (UI + API + schema). Details: `TASK_01_replace_plan_session_with_focus_timer.md`.
- D-010 [APPLIED; owner said go without objecting] The timer writes one DB row when finished, not when started (state stays in localStorage while running). Removes the need to delete a half-created session on discard.
- D-011 [APPLIED; owner said go without objecting] Keep table `study_sessions` and route `/api/sessions` names; only the UI says "focus". Avoids a rename migration and wide churn.
- D-012 [APPLIED, assumption A3] The calendar keeps showing finished focus sessions (read-only history, click to edit). All "Plan session" entry points were removed.
- D-013 [APPLIED] A finished session can only be corrected in `subject_id`, `objective`, `actual_minutes` (dates, start time and timer length are fixed). Reason: it records something that happened.
- D-014 [APPLIED] Timers saved in the old format (before this change) are discarded on load, because their server-side session no longer exists after migration 002. Users with a timer running during deploy lose it.
- D-008 [PENDING, owner decision] Legacy layer (`backend/api|repository|services|models|structures|algorithms`, `frontend/app.js` and `style.css`) and the stale tests: delete, or keep as coursework? Agent recommendation: remove from the live repo (or move to an `archive/` folder) and fix or delete the tests that depend on it, after running the suite to confirm what fails.
- D-015 [DECIDED by owner 2026-12-11, TASK 02] The theme slider has three positions (Light, System, Dark), the same set as the Settings page.
- D-016 [APPLIED, TASK 02] The slider is a native range input. Keyboard and screen-reader behaviour come with it, and its `slider` role cannot clash with the Settings radios that the e2e test clicks by name.
- D-017 [APPLIED, TASK 02] Theme changes are optimistic and saved 400 ms after the last change, with rollback and a toast on failure. The pending save lives outside React so closing the mobile drawer does not drop it.
- D-018 [APPLIED, TASK 02] The Settings page theme control is unchanged. Both controls use `me.settings.theme`, so there is one source of truth and `App.tsx` `Gate` still applies the class.
- D-019 [DECIDED by owner 2026-12-11, TASK 02 revision] The sidebar control is a small Light/Dark switch only. "System" is removed from the sidebar and stays on the Settings page. Supersedes D-015 and D-016 (three positions, native range input). A user whose saved theme is "System" sees the mode their device uses now; the first click saves an explicit Light or Dark. D-017 and D-018 still apply.

