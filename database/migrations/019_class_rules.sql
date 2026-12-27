-- Run this once on an existing database, after 016. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/019_class_rules.sql.
--
-- The database now refuses empty names and impossible terms. If something breaks a rule already, this
-- stops and changes nothing. database/checks/problems.sql lists it.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.enrolls_section_idx') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 016 is missing.';
    END IF;
END;
$$;

-- Two years in a row, such as 2026-2027. 1 and 2 are the semesters, and 3 is the summer term
ALTER TABLE public.offering_schedule ADD CONSTRAINT offering_schedule_term_check CHECK (
    CASE WHEN academic_year ~ '^[0-9]{4}-[0-9]{4}$' THEN right(academic_year, 4)::integer = left(academic_year, 4)::integer + 1 ELSE false END
    AND semester BETWEEN 1 AND 3
);
ALTER TABLE public.section ADD CONSTRAINT section_names_check
    CHECK (btrim(section_code) <> '' AND btrim(subject_code) <> '' AND btrim(subject_name) <> '');
ALTER TABLE public.learning_outcome ADD CONSTRAINT learning_outcome_text_check CHECK (code >= 1 AND btrim(description) <> '');
ALTER TABLE public.assessment ADD CONSTRAINT assessment_names_check CHECK (btrim(title) <> '' AND btrim(type) <> '');
ALTER TABLE public.program ADD CONSTRAINT program_name_check CHECK (btrim(name) <> '');

COMMIT;
