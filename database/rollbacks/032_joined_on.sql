-- Undoes migration 032. Go back to the older code too.
-- The dates that teachers set are kept in rollback_032_joined_on, because the older table has no place for them.
-- Attendance marks stay as they are.

BEGIN;

CREATE TABLE public.rollback_032_joined_on AS SELECT id AS enrollment_id, class_id, joined_on FROM public.enrollments WHERE joined_on IS NOT NULL;
ALTER TABLE public.enrollments DROP COLUMN joined_on;

COMMIT;
