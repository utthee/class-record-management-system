-- Undoes migration 010. Go back to the older code too.
--
-- Every assessment gets its old benchmark back, also if it was renamed. Assessments that were
-- added after the migration get 60%, which is what the old form suggested.

BEGIN;

ALTER TABLE public.assessment ADD COLUMN benchmark real;
UPDATE public.assessment a SET benchmark = COALESCE((
    SELECT r.benchmark FROM public.removed_benchmark r
    WHERE (r.title, r.section_code, r.academic_year, r.semester, r.subject_code)
        = (a.title, a.section_code, a.academic_year, a.semester, a.subject_code)
), 0.6);
ALTER TABLE public.assessment ALTER COLUMN benchmark SET NOT NULL;

ALTER TABLE public.assessment DROP CONSTRAINT assessment_values_check;
ALTER TABLE public.assessment ADD CONSTRAINT assessment_values_check
    CHECK (max_score > 0 AND weight > 0 AND weight <= 1 AND benchmark > 0 AND benchmark <= 1);
DROP TABLE public.removed_benchmark;

COMMIT;
