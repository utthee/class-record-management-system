-- Run this once on an existing database, after 002. Back up the database first:
--   pg_dump -U postgres -d mcs -Fc -f mcs_before_003.dump
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/003_student_change_log.sql.

BEGIN;

-- Corrections made with "flask correct-student". There is no foreign key, so
-- the history stays when a student ID changes or a student is deleted.
CREATE TABLE public.student_change_log (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    changed_by character varying(255) NOT NULL,
    computer_user character varying(255) NOT NULL,
    student_id character varying(10) NOT NULL,
    changes jsonb NOT NULL
);

COMMIT;
