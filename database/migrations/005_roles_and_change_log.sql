-- Run this once on an existing database, after 004. Back up the database first.
-- Do NOT run it on the real database until the grades release (004) is live and
-- verified. Follow docs/releasing-roles.md.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/005_roles_and_change_log.sql.
--
-- Every existing user becomes a teacher who waits for approval. Before the app
-- reopens, run "flask import-teachers" and "flask make-admin". No class, score or
-- grade is changed.

BEGIN;

DO $$
DECLARE
    duplicates integer;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'takes' AND column_name = 'needs_review'
    ) THEN
        RAISE EXCEPTION 'Nothing was changed. Finish the grades release first: migration 004 is missing.';
    END IF;

    SELECT count(*) INTO duplicates FROM (
        SELECT 1 FROM public.users GROUP BY lower(email) HAVING count(*) > 1
    ) AS same_email;
    IF duplicates > 0 THEN
        RAISE EXCEPTION 'Nothing was changed. Fix this first: % emails are in the users table more than once, in upper and lower case.', duplicates;
    END IF;
END;
$$;

ALTER TABLE public.users
    ADD COLUMN role character varying(10) DEFAULT 'teacher' NOT NULL,
    ADD COLUMN status character varying(10) DEFAULT 'waiting' NOT NULL,
    ADD COLUMN faculty_id character varying(10),
    ADD COLUMN department character varying(100),
    ADD CONSTRAINT users_role_check CHECK (role IN ('teacher', 'admin')),
    ADD CONSTRAINT users_status_check CHECK (status IN ('waiting', 'active', 'declined', 'inactive')),
    ADD CONSTRAINT users_faculty_id_key UNIQUE (faculty_id);

-- The same email in upper and lower case is one account.
CREATE UNIQUE INDEX users_lower_email_key ON public.users (lower(email));

-- When an admin or maintainer last changed the email, so teachers can be told.
ALTER TABLE public.students ADD COLUMN email_changed_at timestamp with time zone;

-- Every admin action and maintainer command. There are no foreign keys, so the
-- history stays when a user or student changes.
CREATE TABLE public.change_log (
    id integer GENERATED ALWAYS AS IDENTITY,
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    changed_by character varying(255) NOT NULL,
    user_id integer,
    computer_user character varying(255),
    action character varying(50) NOT NULL,
    target character varying(255) NOT NULL,
    changes jsonb NOT NULL,
    CONSTRAINT change_log_pkey PRIMARY KEY (id),
    CONSTRAINT change_log_source_check CHECK ((user_id IS NULL) <> (computer_user IS NULL))
);

CREATE FUNCTION public.keep_change_log() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    RAISE EXCEPTION 'The change log cannot be edited or deleted.';
END;
$$;

-- Move the student corrections into the new log, in the same order.
INSERT INTO public.change_log (changed_at, changed_by, computer_user, action, target, changes)
SELECT changed_at, changed_by, computer_user, 'correct_student', student_id, changes
FROM public.student_change_log ORDER BY id;

UPDATE public.students SET email_changed_at = corrected.changed_at
FROM (
    SELECT COALESCE(changes -> 'student_id' ->> 1, student_id) AS student_id, max(changed_at) AS changed_at
    FROM public.student_change_log WHERE changes ? 'email' GROUP BY 1
) AS corrected
WHERE students.student_id = corrected.student_id;

DROP TABLE public.student_change_log;

CREATE TRIGGER keep_change_log BEFORE UPDATE OR DELETE OR TRUNCATE ON public.change_log
    FOR EACH STATEMENT EXECUTE FUNCTION public.keep_change_log();

COMMIT;
