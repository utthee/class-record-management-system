-- Run this once on an existing database, right after 005. Back up the database first.
-- Follow docs/releasing-roles.md.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/006_email_notices.sql.

BEGIN;

-- Which email change a teacher has already seen. A later change of the same
-- student has a newer date, so its notice is shown again.
CREATE TABLE public.dismissed_email_notice (
    user_id integer NOT NULL,
    student_id character varying(10) NOT NULL,
    email_changed_at timestamp with time zone NOT NULL,
    CONSTRAINT dismissed_email_notice_pkey PRIMARY KEY (user_id, student_id),
    CONSTRAINT dismissed_email_notice_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE,
    CONSTRAINT dismissed_email_notice_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
);

COMMIT;
