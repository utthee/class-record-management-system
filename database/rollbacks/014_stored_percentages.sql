-- Undoes migration 014. Go back to the older code too, then run "flask recalculate-grades", which
-- fills in the percentages that changed in the meantime.

BEGIN;

ALTER TABLE public.enrolls ADD COLUMN grade double precision;

UPDATE public.enrolls e SET grade = (data ->> 'grade')::double precision
FROM public.removed_data
WHERE source = 'enrolls.grade' AND e.student_id = data ->> 'student_id'
  AND e.section_code = data ->> 'section_code' AND e.subject_code = data ->> 'subject_code'
  AND e.academic_year = data ->> 'academic_year' AND e.semester = (data ->> 'semester')::integer;
DELETE FROM public.removed_data WHERE source = 'enrolls.grade';

COMMIT;
