-- Undoes migration 006. Only the record of dismissed notices is lost, so teachers
-- would see them again. The email changes stay in the change log.

BEGIN;

DROP TABLE public.dismissed_email_notice;

COMMIT;
