-- Undoes migration 025. Undo the later ones first. Links to outcomes of general education are kept in
-- rollback_025_ge_links, because the older tables have no place for them.

BEGIN;

CREATE TABLE public.rollback_025_ge_links AS
SELECT l.*, lo.description FROM public.learning_outcome_links l JOIN public.learning_outcomes lo ON lo.id = l.learning_outcome_id
JOIN public.outcomes o ON o.id = l.outcome_id WHERE o.program_id IS NULL;
DROP VIEW IF EXISTS replaced.class_ids;
DROP TABLE public.learning_outcome_links;
DROP TABLE public.learning_outcomes;
DROP TABLE public.classes;
ALTER TABLE replaced.section SET SCHEMA public;
ALTER TABLE replaced.learning_outcome SET SCHEMA public;
ALTER TABLE replaced.learning_outcome_link SET SCHEMA public;

COMMIT;
