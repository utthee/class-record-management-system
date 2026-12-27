-- Undoes migration 020. The old details come back, except of students who were changed again since.
-- If 020 turned on the rules of 018, they are turned off again, because the old details break them.

BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.removed_data WHERE source = '020 turned on the rules of 018') THEN
        ALTER TABLE public.students
            DROP CONSTRAINT students_names_check, DROP CONSTRAINT students_email_check, DROP CONSTRAINT students_year_level_check;
        ALTER TABLE public.students ADD CONSTRAINT students_email_key UNIQUE (email);
        CREATE INDEX students_lower_email_idx ON public.students (lower(email));
        DROP INDEX public.students_lower_email_key;
    END IF;
END;
$$;

UPDATE public.students s SET
    email = data ->> 'email', first_name = data ->> 'first_name', last_name = data ->> 'last_name', year_level = (data ->> 'year_level')::integer
FROM public.removed_data
WHERE source = '020 students' AND s.student_id = data ->> 'student_id' AND s.email = data ->> 'fixed_email';

DELETE FROM public.removed_data WHERE source LIKE '020 %';

COMMIT;
