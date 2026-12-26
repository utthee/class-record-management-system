-- Undoes migration 002. Nothing is lost except the current logins.
-- Go back to the older code too, because the newer code needs this table.

BEGIN;

DROP TABLE public.login_session;

COMMIT;
