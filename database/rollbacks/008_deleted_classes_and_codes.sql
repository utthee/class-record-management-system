-- Undoes migration 008. Go back to the older code too.
--
-- The older code can't hide deleted classes, so they appear again with everything in them.
-- Which ones were deleted, and the codes of deleted outcomes, are saved in the rollback_008 tables.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_008_deleted_section (
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    deleted_at timestamp with time zone NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_008_deleted_section (section_code, subject_code, academic_year, semester, deleted_at)
SELECT section_code, subject_code, academic_year, semester, deleted_at FROM public.section WHERE deleted_at IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.rollback_008_deleted_outcome_code (
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_008_deleted_outcome_code (program_code, code)
SELECT program_code, code FROM public.deleted_outcome_code;

ALTER TABLE public.section DROP COLUMN deleted_at;
DROP TABLE public.deleted_outcome_code;

COMMIT;
