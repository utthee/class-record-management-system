-- Run this once on an existing database, after 010. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/011_new_students.sql.
--
-- Teachers can add students who are not in the system yet. An admin reviews them later.
-- Existing students are not changed, and none of them needs a review.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.removed_benchmark') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 010 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.students
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN added_by integer CONSTRAINT students_added_by_fkey REFERENCES public.users(id),
    ADD COLUMN added_at timestamp with time zone;

-- To find the same email or name quickly, also with many students
CREATE INDEX students_lower_email_idx ON public.students (lower(email));
CREATE INDEX students_lower_name_idx ON public.students (lower(last_name), lower(first_name));
CREATE INDEX students_program_idx ON public.students (program_code);
CREATE INDEX students_needs_review_idx ON public.students (added_at) WHERE needs_review;

COMMIT;
