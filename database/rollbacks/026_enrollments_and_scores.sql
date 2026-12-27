-- Undoes migration 026. Undo the later ones first.

BEGIN;

DELETE FROM public.removed_data WHERE source = 'removed_benchmark';
DROP TABLE public.scores;
DROP TABLE public.assessment_learning_outcomes;
DROP TABLE public.assessments;
DROP TABLE public.enrollments;
DROP FUNCTION public.add_empty_scores();
ALTER TABLE replaced.enrolls SET SCHEMA public;
ALTER TABLE replaced.assessment SET SCHEMA public;
ALTER TABLE replaced.assessment_learning_outcome SET SCHEMA public;
ALTER TABLE replaced.takes SET SCHEMA public;
ALTER TABLE replaced.removed_benchmark SET SCHEMA public;
ALTER FUNCTION replaced.add_assessment() SET SCHEMA public;
ALTER FUNCTION replaced.student_enrolls() SET SCHEMA public;

COMMIT;
