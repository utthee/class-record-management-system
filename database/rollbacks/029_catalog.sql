-- Undoes migration 029. Go back to the older code too.
-- Imported records stay. Their sources, what still needed a review, and the colleges and departments
-- of programs are kept in rollback_029_catalog, because the older tables have no place for them.

BEGIN;

CREATE TABLE public.rollback_029_catalog AS
    SELECT 'colleges' AS table_name, id, needs_review, source, NULL::integer AS college_id, NULL::integer AS department_id FROM public.colleges WHERE needs_review OR source IS NOT NULL
    UNION ALL SELECT 'departments', id, needs_review, source, NULL, NULL FROM public.departments WHERE needs_review OR source IS NOT NULL
    UNION ALL SELECT 'programs', id, needs_review, source, college_id, department_id FROM public.programs WHERE needs_review OR source IS NOT NULL OR college_id IS NOT NULL OR department_id IS NOT NULL
    UNION ALL SELECT 'outcomes', id, needs_review, source, NULL, NULL FROM public.outcomes WHERE needs_review OR source IS NOT NULL
    UNION ALL SELECT 'courses', id, needs_review, source, NULL, NULL FROM public.courses WHERE source IS NOT NULL
    UNION ALL SELECT 'program_courses', id, needs_review, source, NULL, NULL FROM public.program_courses WHERE needs_review OR source IS NOT NULL;

ALTER TABLE public.colleges DROP COLUMN needs_review, DROP COLUMN source;
ALTER TABLE public.departments DROP COLUMN needs_review, DROP COLUMN source;
ALTER TABLE public.programs DROP COLUMN college_id, DROP COLUMN department_id, DROP COLUMN needs_review, DROP COLUMN source;
ALTER TABLE public.outcomes DROP COLUMN needs_review, DROP COLUMN source;
ALTER TABLE public.courses DROP COLUMN source;
ALTER TABLE public.program_courses DROP COLUMN needs_review, DROP COLUMN source;

COMMIT;
