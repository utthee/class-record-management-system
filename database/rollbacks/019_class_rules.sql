-- Undoes migration 019.

BEGIN;

ALTER TABLE public.offering_schedule DROP CONSTRAINT offering_schedule_term_check;
ALTER TABLE public.section DROP CONSTRAINT section_names_check;
ALTER TABLE public.learning_outcome DROP CONSTRAINT learning_outcome_text_check;
ALTER TABLE public.assessment DROP CONSTRAINT assessment_names_check;
ALTER TABLE public.program DROP CONSTRAINT program_name_check;

COMMIT;
