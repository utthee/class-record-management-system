-- Undoes migration 018.

BEGIN;

ALTER TABLE public.students
    DROP CONSTRAINT students_names_check, DROP CONSTRAINT students_email_check, DROP CONSTRAINT students_year_level_check;
ALTER TABLE public.students ADD CONSTRAINT students_email_key UNIQUE (email);
CREATE INDEX students_lower_email_idx ON public.students (lower(email));
DROP INDEX public.students_lower_email_key;

COMMIT;
