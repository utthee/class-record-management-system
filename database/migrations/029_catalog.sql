-- Run this once on an existing database, after 028. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/029_catalog.sql.
--
-- Prepares for importing the catalog of the school. It imports nothing by itself. An imported record
-- keeps the link to the official page that it comes from, and needs a review by an admin. A program
-- can belong to a college and a department.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.scores') IS NULL OR to_regnamespace('replaced') IS NOT NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 028 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.colleges
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT colleges_source_check CHECK (source ~ '^https?://');
ALTER TABLE public.departments
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT departments_source_check CHECK (source ~ '^https?://');
ALTER TABLE public.programs
    ADD COLUMN college_id integer,
    ADD COLUMN department_id integer,
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT programs_source_check CHECK (source ~ '^https?://'),
    ADD CONSTRAINT programs_college_fkey FOREIGN KEY (college_id) REFERENCES public.colleges(id) ON DELETE RESTRICT,
    ADD CONSTRAINT programs_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT;
CREATE INDEX programs_college_idx ON public.programs (college_id);
CREATE INDEX programs_department_idx ON public.programs (department_id);
ALTER TABLE public.outcomes
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT outcomes_source_check CHECK (source ~ '^https?://');
ALTER TABLE public.courses  -- needs_review is there already
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT courses_source_check CHECK (source ~ '^https?://');
ALTER TABLE public.program_courses
    ADD COLUMN needs_review boolean DEFAULT false NOT NULL,
    ADD COLUMN source character varying(500),
    ADD CONSTRAINT program_courses_source_check CHECK (source ~ '^https?://');

COMMIT;
