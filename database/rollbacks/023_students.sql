-- Undoes migration 023. Undo the later ones first.

BEGIN;

DROP TABLE public.dismissed_email_notices;
DROP TABLE public.students;
ALTER TABLE replaced.students SET SCHEMA public;
ALTER TABLE replaced.dismissed_email_notice SET SCHEMA public;

COMMIT;
