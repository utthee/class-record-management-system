-- Undoes migration 011. Go back to the older code too.
--
-- Every student stays, also the ones that teachers added. Who added them and who still needs a
-- review is saved in rollback_011_students.

BEGIN;

CREATE TABLE IF NOT EXISTS public.rollback_011_students (
    student_id character varying(10) NOT NULL,
    needs_review boolean NOT NULL,
    added_by integer,
    added_at timestamp with time zone,
    rolled_back_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.rollback_011_students (student_id, needs_review, added_by, added_at)
SELECT student_id, needs_review, added_by, added_at FROM public.students WHERE needs_review OR added_by IS NOT NULL;

DROP INDEX public.students_lower_email_idx;
DROP INDEX public.students_lower_name_idx;
DROP INDEX public.students_program_idx;
ALTER TABLE public.students DROP COLUMN needs_review, DROP COLUMN added_by, DROP COLUMN added_at;

COMMIT;
