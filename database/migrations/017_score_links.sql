-- Run this once on an existing database, after 016. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/017_score_links.sql.
--
-- A score now belongs to an enrollment. Before, the database accepted a score for a student who is
-- not in the class. If there is one, this stops and changes nothing. database/checks/problems.sql lists it.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.enrolls_section_idx') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 016 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.takes ALTER COLUMN academic_year TYPE character varying(9);  -- like in every other table

ALTER TABLE public.takes ADD CONSTRAINT takes_enrolls_fkey
    FOREIGN KEY (student_id, section_code, subject_code, academic_year, semester)
    REFERENCES public.enrolls(student_id, section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

-- The new link does the same: it goes through the enrollment to the student, and removes the scores
-- of a student who is removed from a class
ALTER TABLE public.takes DROP CONSTRAINT takes_student_id_fkey;
DROP TRIGGER before_unenroll_student ON public.enrolls;
DROP FUNCTION public.unenroll_student();

COMMIT;
