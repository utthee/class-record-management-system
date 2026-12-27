-- Run this once on an existing database, after 031. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/032_joined_on.sql.
--
-- Adds the date that a student joined a class late. It is empty for everybody at first, which means that the
-- student was there from the start. When a student was added to the app says nothing about that. No mark and
-- no grade changes.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.attendance_sessions') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 031 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.enrollments ADD COLUMN joined_on date;

COMMIT;
