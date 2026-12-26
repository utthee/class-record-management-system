-- Undoes migration 009. Go back to the older code too.
--
-- Every class uses 60% again. Targets that were changed are saved in rollback_009_outcome_target,
-- where learning_outcome_code is NULL for the target of the whole class.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_009_outcome_target (
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    learning_outcome_code integer,
    target smallint NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_009_outcome_target (section_code, subject_code, academic_year, semester, learning_outcome_code, target)
SELECT section_code, subject_code, academic_year, semester, NULL, outcome_target FROM public.section WHERE outcome_target <> 60
UNION ALL
SELECT section_code, subject_code, academic_year, semester, code, target FROM public.learning_outcome WHERE target IS NOT NULL;

ALTER TABLE public.section DROP COLUMN outcome_target;
ALTER TABLE public.learning_outcome DROP COLUMN target;

COMMIT;
