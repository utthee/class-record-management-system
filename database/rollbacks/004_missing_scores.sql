-- Undoes migration 004. Go back to the older code too.
--
-- The older tables can't hold an empty score, so every missing score becomes 0.
-- They are listed first in the table rollback_004_missing_scores, which stays.
-- To get back the exact data from before 004, restore the backup instead.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_004_missing_scores (
    student_id character varying(10) NOT NULL,
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(20) NOT NULL,
    semester integer NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_004_missing_scores (student_id, title, section_code, subject_code, academic_year, semester)
SELECT student_id, title, section_code, subject_code, academic_year, semester
FROM public.takes WHERE score IS NULL;

ALTER TABLE public.assessment DROP CONSTRAINT assessment_values_check;
ALTER TABLE public.takes DROP CONSTRAINT takes_needs_review_check;
ALTER TABLE public.takes DROP CONSTRAINT takes_score_check;
ALTER TABLE public.takes DROP COLUMN needs_review;

UPDATE public.takes SET score = 0 WHERE score IS NULL;
ALTER TABLE public.takes ALTER COLUMN score SET DEFAULT 0;
ALTER TABLE public.takes ALTER COLUMN score SET NOT NULL;

UPDATE public.enrolls SET grade = 0 WHERE grade IS NULL;
ALTER TABLE public.enrolls ALTER COLUMN grade SET NOT NULL;

COMMIT;
