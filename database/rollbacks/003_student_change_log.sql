-- Undoes migration 003. This DELETES the history of corrections, so save it first:
--   pg_dump -U postgres -d mcs -t public.student_change_log -Fc -f student_change_log.dump

BEGIN;

DROP TABLE public.student_change_log;

COMMIT;
