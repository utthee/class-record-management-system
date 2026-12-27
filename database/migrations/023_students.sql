-- Run this once on an existing database, after 022. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/023_students.sql.
--
-- Students get an ID that never changes. What the school calls the student ID, such as 2026-0001, is
-- now student_number, so it can be corrected without touching anything else. Programs are linked by ID.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.programs') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 022 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.students SET SCHEMA replaced;
ALTER TABLE public.dismissed_email_notice SET SCHEMA replaced;

CREATE TABLE public.students (
    id integer GENERATED ALWAYS AS IDENTITY,
    student_number character varying(10) NOT NULL,  -- the ID from the school, such as 2026-0001
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    year_level integer NOT NULL,
    program_id integer,
    email character varying(255) NOT NULL,
    email_changed_at timestamp with time zone,  -- when an admin or the official list changed it
    needs_review boolean DEFAULT false NOT NULL,
    created_by integer,  -- the teacher who added the student
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT students_pkey PRIMARY KEY (id),
    CONSTRAINT students_number_key UNIQUE (student_number),
    CONSTRAINT students_names_check CHECK (btrim(student_number) <> '' AND btrim(first_name) <> '' AND btrim(last_name) <> ''),
    CONSTRAINT students_email_check CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT students_year_level_check CHECK (year_level BETWEEN 1 AND 9),
    CONSTRAINT students_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE RESTRICT,
    CONSTRAINT students_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE RESTRICT
);

INSERT INTO public.students (student_number, first_name, last_name, year_level, program_id, email, email_changed_at, needs_review, created_by, created_at, updated_at)
SELECT s.student_id, s.first_name, s.last_name, s.year_level, p.id, s.email, s.email_changed_at, s.needs_review, s.added_by, s.added_at, NULL
FROM replaced.students s LEFT JOIN public.programs p ON p.code = upper(btrim(s.program_code))
ORDER BY s.student_id;

CREATE UNIQUE INDEX students_lower_email_key ON public.students (lower(email));
CREATE INDEX students_lower_name_idx ON public.students (lower(last_name), lower(first_name));
CREATE INDEX students_program_idx ON public.students (program_id);
CREATE INDEX students_needs_review_idx ON public.students (created_at) WHERE needs_review;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.students FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.dismissed_email_notices (
    user_id integer NOT NULL,
    student_id integer NOT NULL,
    email_changed_at timestamp with time zone NOT NULL,
    CONSTRAINT dismissed_email_notices_pkey PRIMARY KEY (user_id, student_id),
    CONSTRAINT dismissed_email_notices_user_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE,
    CONSTRAINT dismissed_email_notices_student_fkey FOREIGN KEY (student_id) REFERENCES public.students(id) ON DELETE CASCADE
);
CREATE INDEX dismissed_email_notices_student_idx ON public.dismissed_email_notices (student_id);
INSERT INTO public.dismissed_email_notices (user_id, student_id, email_changed_at)
SELECT d.user_id, s.id, d.email_changed_at FROM replaced.dismissed_email_notice d JOIN public.students s ON s.student_number = d.student_id;

COMMIT;
