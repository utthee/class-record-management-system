-- Run this once on an existing database. Back up the database first.
-- New databases created from schema.sql already include these changes.

BEGIN;

-- Include the subject, so a student can be in section CS3 of two subjects
-- in the same semester.
ALTER TABLE public.enrolls DROP CONSTRAINT enrolls_pkey;
ALTER TABLE public.enrolls ADD CONSTRAINT enrolls_pkey
    PRIMARY KEY (student_id, section_code, subject_code, academic_year, semester);

-- Allow assessment titles longer than 20 characters.
ALTER TABLE public.assessment ALTER COLUMN title TYPE character varying(100);
ALTER TABLE public.assessment_learning_outcome ALTER COLUMN title TYPE character varying(100);
ALTER TABLE public.takes ALTER COLUMN title TYPE character varying(100);

COMMIT;
