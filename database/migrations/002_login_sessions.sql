-- Run this once on an existing database, after 001. Back up the database first:
--   pg_dump -U postgres -d mcs -Fc -f mcs_before_002.dump
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/002_login_sessions.sql.

BEGIN;

-- One row per active login. Signing out deletes it.
CREATE TABLE public.login_session (
    id character varying(32) NOT NULL,
    user_id integer NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT login_session_pkey PRIMARY KEY (id),
    CONSTRAINT login_session_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);

COMMIT;
