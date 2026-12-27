-- Undoes migration 031. Go back to the older code too.
-- Class days, marks and settings are kept in rollback_031_sessions, rollback_031_marks and
-- rollback_031_settings, because the older tables have no place for them.
-- A category that attendance counted in stays, as a normal category without assessments. The older code
-- marks those grades as Incomplete, so nobody gets a final grade that silently leaves attendance out.

BEGIN;

CREATE TABLE public.rollback_031_sessions AS SELECT * FROM public.attendance_sessions;
CREATE TABLE public.rollback_031_marks AS SELECT * FROM public.attendance_marks;
CREATE TABLE public.rollback_031_settings AS
    SELECT cl.id AS class_id, late_percent, absence_limit, g.id AS category_id FROM public.classes cl
    LEFT JOIN public.grade_categories g ON g.class_id = cl.id AND g.is_attendance
    WHERE late_percent <> 50 OR absence_limit IS NOT NULL OR g.id IS NOT NULL;

DROP TABLE public.attendance_marks;
DROP TABLE public.attendance_sessions;
DROP INDEX public.grade_categories_attendance_key;
ALTER TABLE public.grade_categories DROP COLUMN is_attendance;
ALTER TABLE public.classes DROP COLUMN late_percent, DROP COLUMN absence_limit;

COMMIT;
