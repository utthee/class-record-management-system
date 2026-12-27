-- Run this once on an existing database, after 016. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/018_student_rules.sql.
--
-- The database now refuses what the app refuses. If a student breaks a rule already, this stops
-- and changes nothing. database/checks/problems.sql lists them.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.enrolls_section_idx') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 016 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.students
    ADD CONSTRAINT students_names_check CHECK (btrim(student_id) <> '' AND btrim(first_name) <> '' AND btrim(last_name) <> ''),
    ADD CONSTRAINT students_email_check CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    ADD CONSTRAINT students_year_level_check CHECK (year_level BETWEEN 1 AND 9);

-- Ana@g.msuiit.edu.ph and ana@g.msuiit.edu.ph are the same address. One strict index replaces two
CREATE UNIQUE INDEX students_lower_email_key ON public.students (lower(email));
DROP INDEX public.students_lower_email_idx;
ALTER TABLE public.students DROP CONSTRAINT students_email_key;

COMMIT;
