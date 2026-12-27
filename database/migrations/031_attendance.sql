-- Run this once on an existing database, after 030. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/031_attendance.sql.
--
-- Adds class days and attendance marks. Attendance counts in no grade until a teacher turns it on, so no
-- grade changes here.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.grade_categories') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 030 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.classes
    ADD COLUMN late_percent numeric(5,2) DEFAULT 50 NOT NULL,
    ADD COLUMN absence_limit smallint,
    ADD CONSTRAINT classes_late_percent_check CHECK (late_percent BETWEEN 0 AND 100),
    ADD CONSTRAINT classes_absence_limit_check CHECK (absence_limit > 0);
ALTER TABLE public.grade_categories ADD COLUMN is_attendance boolean DEFAULT false NOT NULL;
CREATE UNIQUE INDEX grade_categories_attendance_key ON public.grade_categories (class_id) WHERE is_attendance;

CREATE TABLE public.attendance_sessions (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    held_on date NOT NULL,
    label character varying(50) DEFAULT '' NOT NULL,  -- such as Lecture or Lab, to have two on the same day
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT attendance_sessions_pkey PRIMARY KEY (id),
    CONSTRAINT attendance_sessions_class_key UNIQUE (id, class_id),  -- for marks, which check the class
    CONSTRAINT attendance_sessions_label_check CHECK (label = btrim(label)),
    CONSTRAINT attendance_sessions_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX attendance_sessions_day_key ON public.attendance_sessions (class_id, held_on, lower(label));
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.attendance_sessions FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- A student without a row, or without a status, is not marked. That is never the same as absent
CREATE TABLE public.attendance_marks (
    session_id integer NOT NULL,
    enrollment_id integer NOT NULL,
    class_id integer NOT NULL,
    status character varying(10),
    note character varying(200),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT attendance_marks_pkey PRIMARY KEY (session_id, enrollment_id),
    CONSTRAINT attendance_marks_status_check CHECK (status IN ('present', 'late', 'absent', 'excused')),
    CONSTRAINT attendance_marks_values_check CHECK ((status IS NOT NULL OR note IS NOT NULL) AND btrim(note) <> ''),
    CONSTRAINT attendance_marks_session_fkey FOREIGN KEY (session_id, class_id) REFERENCES public.attendance_sessions(id, class_id) ON DELETE RESTRICT,
    CONSTRAINT attendance_marks_enrollment_fkey FOREIGN KEY (enrollment_id, class_id) REFERENCES public.enrollments(id, class_id) ON DELETE RESTRICT
);
CREATE INDEX attendance_marks_enrollment_idx ON public.attendance_marks (enrollment_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.attendance_marks FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

COMMIT;
