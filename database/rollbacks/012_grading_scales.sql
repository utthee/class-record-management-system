-- Undoes migration 012. Go back to the older code too.
--
-- Every class uses the original scale again, so grades of classes with another scale change back.
-- Those scales, and the settings of the school, are saved in rollback_012_grading_scale and
-- rollback_012_school_setting.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_012_grading_scale (
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    grading_scale numeric(5,2)[] NOT NULL,
    has_custom_scale boolean NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_012_grading_scale (section_code, subject_code, academic_year, semester, grading_scale, has_custom_scale)
SELECT section_code, subject_code, academic_year, semester, grading_scale, has_custom_scale
FROM public.section WHERE grading_scale <> '{98,92,86,80,74,68,62,56,50}' OR has_custom_scale;

CREATE TABLE IF NOT EXISTS public.rollback_012_school_setting (
    grading_scale numeric(5,2)[] NOT NULL,
    can_customize_scale boolean NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_012_school_setting (grading_scale, can_customize_scale)
SELECT grading_scale, can_customize_scale FROM public.school_setting;

ALTER TABLE public.section DROP COLUMN grading_scale, DROP COLUMN has_custom_scale;
DROP TABLE public.school_setting;
DROP FUNCTION public.is_grading_scale(numeric[]);

COMMIT;
