-- Undoes migration 007. Go back to the older code too.
--
-- Classes, learning outcomes, scores and grades are not touched. The programs, their
-- outcomes and the links are saved first in the rollback_007 tables, which stay.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_007_program_outcome (
    program_code character varying(10) NOT NULL,
    program_name character varying(128) NOT NULL,
    outcome_id integer NOT NULL,
    code character varying(10) NOT NULL,
    description character varying(500) NOT NULL,
    display_order integer NOT NULL,
    is_active boolean NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_007_program_outcome (program_code, program_name, outcome_id, code, description, display_order, is_active)
SELECT p.code, p.name, o.id, o.code, o.description, o.display_order, o.is_active
FROM public.program p JOIN public.program_outcome o ON o.program_code = p.code;

CREATE TABLE IF NOT EXISTS public.rollback_007_learning_outcome_link (
    learning_outcome_code integer NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    program_outcome_id integer NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_007_learning_outcome_link
    (learning_outcome_code, section_code, subject_code, academic_year, semester, program_outcome_id)
SELECT learning_outcome_code, section_code, subject_code, academic_year, semester, program_outcome_id
FROM public.learning_outcome_link;

DROP TABLE public.learning_outcome_link;
DROP TABLE public.program_outcome;
DROP TABLE public.program;

COMMIT;
