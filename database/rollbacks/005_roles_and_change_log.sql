-- Undoes migration 005. Go back to the older code too, which reads the approved
-- list from TEACHER_EMAILS in .env again.
--
-- Classes, scores and grades are not touched. Roles, statuses, faculty details and
-- the complete change log are saved first in rollback_005_users and
-- rollback_005_change_log, which stay.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_005_users (
    user_id integer NOT NULL,
    email character varying(255) NOT NULL,
    role character varying(10) NOT NULL,
    status character varying(10) NOT NULL,
    faculty_id character varying(10),
    department character varying(100),
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_005_users (user_id, email, role, status, faculty_id, department)
SELECT id, email, role, status, faculty_id, department FROM public.users;

CREATE TABLE IF NOT EXISTS public.rollback_005_change_log (
    id integer NOT NULL,
    changed_at timestamp with time zone NOT NULL,
    changed_by character varying(255) NOT NULL,
    user_id integer,
    computer_user character varying(255),
    action character varying(50) NOT NULL,
    target character varying(255) NOT NULL,
    changes jsonb NOT NULL,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_005_change_log (id, changed_at, changed_by, user_id, computer_user, action, target, changes)
SELECT id, changed_at, changed_by, user_id, computer_user, action, target, changes FROM public.change_log;

-- The older table only has corrections of students.
CREATE TABLE public.student_change_log (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    changed_by character varying(255) NOT NULL,
    computer_user character varying(255) NOT NULL,
    student_id character varying(10) NOT NULL,
    changes jsonb NOT NULL
);
INSERT INTO public.student_change_log (changed_at, changed_by, computer_user, student_id, changes)
SELECT changed_at, changed_by, COALESCE(computer_user, 'admin area'), target, changes
FROM public.change_log WHERE action = 'correct_student' ORDER BY id;

DROP TABLE public.change_log;
DROP FUNCTION public.keep_change_log();

ALTER TABLE public.students DROP COLUMN email_changed_at;

DROP INDEX public.users_lower_email_key;
ALTER TABLE public.users
    DROP COLUMN role,
    DROP COLUMN status,
    DROP COLUMN faculty_id,
    DROP COLUMN department;

COMMIT;
