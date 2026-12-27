-- Run this once on an existing database, after 015. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/016_indexes.sql.
--
-- Only makes searches faster and removes what was there twice. Measured with 230,000 students and
-- 2.8 million scores: without these, every page of a class read all enrollments of the school.

BEGIN;

DO $$
BEGIN
    IF (SELECT data_type FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'takes' AND column_name = 'score') <> 'numeric' THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 015 is missing.';
    END IF;
END;
$$;

-- The students, assessments and scores of one class, and the classes of one teacher
CREATE INDEX enrolls_section_idx ON public.enrolls (section_code, subject_code, academic_year, semester);
CREATE INDEX assessment_section_idx ON public.assessment (section_code, subject_code, academic_year, semester);
CREATE INDEX takes_assessment_idx ON public.takes (section_code, subject_code, academic_year, semester, title);
CREATE INDEX section_user_idx ON public.section (user_id);

-- users_lower_email_key is stricter, and enrolls_section_fkey is the same link
ALTER TABLE public.users DROP CONSTRAINT users_email_key;
ALTER TABLE public.enrolls DROP CONSTRAINT section_fkey;

-- The same functions as in schema.sql. In older databases, only the spaces are different
CREATE OR REPLACE FUNCTION public.add_assessment() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
  INSERT INTO takes (student_id, title, section_code, academic_year, semester, subject_code)
  SELECT student_id, NEW.title, section_code, academic_year, semester, subject_code
  FROM enrolls
  WHERE section_code  = NEW.section_code
    AND academic_year = NEW.academic_year
    AND semester      = NEW.semester
    AND subject_code  = NEW.subject_code;
  RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION public.student_enrolls() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
  INSERT INTO takes (student_id, title, section_code, academic_year, semester, subject_code)
  SELECT NEW.student_id, title, section_code, academic_year, semester, subject_code
  FROM assessment
  WHERE section_code  = NEW.section_code
    AND academic_year = NEW.academic_year
    AND semester      = NEW.semester
    AND subject_code  = NEW.subject_code;
  RETURN NULL;
END;
$$;

COMMIT;
