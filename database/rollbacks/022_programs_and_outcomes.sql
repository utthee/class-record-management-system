-- Undoes migration 022. Undo the later ones first. Outcomes of general education are kept in
-- rollback_022_ge_outcomes, because the older tables have no place for them.

BEGIN;

CREATE TABLE public.rollback_022_ge_outcomes AS SELECT * FROM public.outcomes WHERE program_id IS NULL;
DROP TABLE public.deleted_outcome_codes;
DROP TABLE public.outcomes;
DROP TABLE public.programs;
ALTER TABLE replaced.program SET SCHEMA public;
ALTER TABLE replaced.program_outcome SET SCHEMA public;
ALTER TABLE replaced.deleted_outcome_code SET SCHEMA public;

COMMIT;
