-- The Focus Timer replaces "Plan session". A study session is now a finished timer run:
-- there is no planned/completed status any more and the logged minutes are always present.
-- Completed sessions are kept as focus history; sessions that were only planned are removed.

DELETE FROM study_sessions WHERE status = 'planned';

-- Safety net: a completed session always has actual_minutes, so this should match no rows.
UPDATE study_sessions SET actual_minutes = duration_minutes WHERE actual_minutes IS NULL;

ALTER TABLE study_sessions DROP COLUMN status;      -- also drops the CHECK on the column
ALTER TABLE study_sessions ALTER COLUMN actual_minutes SET NOT NULL;
ALTER TABLE study_sessions
    ADD CONSTRAINT study_sessions_actual_minutes_check CHECK (actual_minutes BETWEEN 5 AND 480);
