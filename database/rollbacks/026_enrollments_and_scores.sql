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

-- 026 needs it when it is run again
CREATE VIEW replaced.class_ids AS
SELECT cl.id AS class_id, cl.section_code, upper(c.code) AS subject_code, t.academic_year, t.semester
FROM public.classes cl JOIN public.courses c ON c.id = cl.course_id JOIN public.terms t ON t.id = cl.term_id;

COMMIT;
