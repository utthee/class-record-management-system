-- Run this once on an existing database, after 009. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/010_remove_benchmark.sql.
--
-- Nothing used the benchmark of an assessment. Learning outcomes have targets instead.
-- Scores, grades and results are not changed.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'section' AND column_name = 'outcome_target') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 009 is missing.';
    END IF;
END;
$$;

-- Only for the rollback. The app never reads it. It follows an assessment that is renamed or deleted.
CREATE TABLE public.removed_benchmark (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    benchmark real NOT NULL,
    CONSTRAINT removed_benchmark_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code),
    CONSTRAINT removed_benchmark_assessment_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code)
        REFERENCES public.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE
);
INSERT INTO public.removed_benchmark
SELECT title, section_code, academic_year, semester, subject_code, benchmark FROM public.assessment;

ALTER TABLE public.assessment DROP CONSTRAINT assessment_values_check;
ALTER TABLE public.assessment DROP COLUMN benchmark;
ALTER TABLE public.assessment ADD CONSTRAINT assessment_values_check
    CHECK (max_score > 0 AND weight > 0 AND weight <= 1);

COMMIT;
