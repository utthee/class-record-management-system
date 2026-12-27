-- Undoes migration 016.

BEGIN;

DROP INDEX public.enrolls_section_idx;
DROP INDEX public.assessment_section_idx;
DROP INDEX public.takes_assessment_idx;
DROP INDEX public.section_user_idx;

ALTER TABLE public.users ADD CONSTRAINT users_email_key UNIQUE (email);
ALTER TABLE public.enrolls ADD CONSTRAINT section_fkey
    FOREIGN KEY (section_code, subject_code, academic_year, semester)
    REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

COMMIT;
