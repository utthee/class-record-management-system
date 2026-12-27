-- Run this once on an existing database, after 025. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/026_enrollments_and_scores.sql.
--
-- Enrollments and assessments get an ID. A score belongs to one enrollment and one assessment, and the
-- database refuses it if these are from different classes. Nothing removes a score on its own anymore.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.learning_outcome_links') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 025 is missing.';
    END IF;
END;
$$;

CREATE TABLE public.enrollments (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    student_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT enrollments_pkey PRIMARY KEY (id),
    CONSTRAINT enrollments_key UNIQUE (class_id, student_id),
    CONSTRAINT enrollments_class_key UNIQUE (id, class_id),  -- for scores, which check the class
    CONSTRAINT enrollments_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT,
    CONSTRAINT enrollments_student_fkey FOREIGN KEY (student_id) REFERENCES public.students(id) ON DELETE RESTRICT
);
INSERT INTO public.enrollments (class_id, student_id, created_at)
SELECT k.class_id, s.id, NULL FROM public.enrolls e JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (e.section_code, upper(btrim(e.subject_code)), e.academic_year, e.semester)
JOIN public.students s ON s.student_number = e.student_id
ORDER BY 1, 2;
CREATE INDEX enrollments_student_idx ON public.enrollments (student_id);

CREATE TABLE public.assessments (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    title character varying(100) NOT NULL,
    description character varying(128) NOT NULL,
    type character varying(50) NOT NULL,
    date_given date NOT NULL,
    max_score integer NOT NULL,
    weight numeric NOT NULL,  -- 0.25 is 25%
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT assessments_pkey PRIMARY KEY (id),
    CONSTRAINT assessments_title_key UNIQUE (class_id, title),
    CONSTRAINT assessments_class_key UNIQUE (id, class_id),  -- for scores, which check the class
    CONSTRAINT assessments_names_check CHECK (btrim(title) <> '' AND btrim(type) <> ''),
    CONSTRAINT assessments_values_check CHECK (max_score > 0 AND weight > 0 AND weight <= 1),
    CONSTRAINT assessments_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT
);
INSERT INTO public.assessments (class_id, title, description, type, date_given, max_score, weight, created_at, updated_at)
SELECT k.class_id, a.title, a.description, a.type, a.date_taken, a.max_score, a.weight, NULL, NULL FROM public.assessment a JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (a.section_code, upper(btrim(a.subject_code)), a.academic_year, a.semester)
ORDER BY 1, a.date_taken, a.title;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.assessments FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- The learning outcomes that an assessment measures. Both must be from the same class
CREATE TABLE public.assessment_learning_outcomes (
    assessment_id integer NOT NULL,
    learning_outcome_id integer NOT NULL,
    class_id integer NOT NULL,
    CONSTRAINT assessment_learning_outcomes_pkey PRIMARY KEY (assessment_id, learning_outcome_id),
    CONSTRAINT assessment_learning_outcomes_assessment_fkey
        FOREIGN KEY (assessment_id, class_id) REFERENCES public.assessments(id, class_id) ON DELETE CASCADE,
    CONSTRAINT assessment_learning_outcomes_lo_fkey
        FOREIGN KEY (learning_outcome_id, class_id) REFERENCES public.learning_outcomes(id, class_id) ON DELETE RESTRICT
);
INSERT INTO public.assessment_learning_outcomes (assessment_id, learning_outcome_id, class_id)
SELECT a.id, lo.id, k.class_id FROM public.assessment_learning_outcome l JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (l.section_code, upper(btrim(l.subject_code)), l.academic_year, l.semester)
JOIN public.assessments a ON a.class_id = k.class_id AND a.title = l.title
JOIN public.learning_outcomes lo ON lo.class_id = k.class_id AND lo.number = l.learning_outcome_code;
CREATE INDEX assessment_learning_outcomes_lo_idx ON public.assessment_learning_outcomes (learning_outcome_id);

-- One row for every student and assessment of a class. Both links check class_id, so a score can't mix
-- a student of one class with an assessment of another
CREATE TABLE public.scores (
    enrollment_id integer NOT NULL,
    assessment_id integer NOT NULL,
    class_id integer NOT NULL,
    score numeric,  -- empty means "not scored yet"
    needs_review boolean DEFAULT false NOT NULL,  -- an old 0 that may be a missing score
    updated_at timestamp with time zone,  -- when the score was saved last. Empty if this is not known
    CONSTRAINT scores_pkey PRIMARY KEY (enrollment_id, assessment_id),
    CONSTRAINT scores_score_check CHECK (score >= 0 AND score < 'Infinity'),
    CONSTRAINT scores_needs_review_check CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0)),
    CONSTRAINT scores_enrollment_fkey FOREIGN KEY (enrollment_id, class_id) REFERENCES public.enrollments(id, class_id) ON DELETE RESTRICT,
    CONSTRAINT scores_assessment_fkey FOREIGN KEY (assessment_id, class_id) REFERENCES public.assessments(id, class_id) ON DELETE RESTRICT
);
INSERT INTO public.scores (enrollment_id, assessment_id, class_id, score, needs_review)
SELECT e.id, a.id, k.class_id, t.score, t.needs_review FROM public.takes t JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (t.section_code, upper(btrim(t.subject_code)), t.academic_year, t.semester)
JOIN public.students s ON s.student_number = t.student_id
JOIN public.enrollments e ON e.class_id = k.class_id AND e.student_id = s.id
JOIN public.assessments a ON a.class_id = k.class_id AND a.title = t.title;
CREATE INDEX scores_assessment_idx ON public.scores (assessment_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.scores FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- New students and new assessments get empty scores right away
CREATE FUNCTION public.add_empty_scores() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF TG_TABLE_NAME = 'enrollments' THEN
        INSERT INTO public.scores (enrollment_id, assessment_id, class_id)
        SELECT NEW.id, id, class_id FROM public.assessments WHERE class_id = NEW.class_id;
    ELSE
        INSERT INTO public.scores (enrollment_id, assessment_id, class_id)
        SELECT id, NEW.id, class_id FROM public.enrollments WHERE class_id = NEW.class_id;
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER add_empty_scores AFTER INSERT ON public.enrollments FOR EACH ROW EXECUTE FUNCTION public.add_empty_scores();
CREATE TRIGGER add_empty_scores AFTER INSERT ON public.assessments FOR EACH ROW EXECUTE FUNCTION public.add_empty_scores();

-- Migration 010 kept old benchmarks in their own table. Only its rollback needs them
INSERT INTO public.removed_data (source, data)
SELECT 'removed_benchmark', jsonb_build_object('assessment_id', a.id, 'benchmark', b.benchmark) FROM public.removed_benchmark b JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (b.section_code, upper(btrim(b.subject_code)), b.academic_year, b.semester)
JOIN public.assessments a ON a.class_id = k.class_id AND a.title = b.title;

ALTER TABLE public.enrolls SET SCHEMA replaced;
ALTER TABLE public.assessment SET SCHEMA replaced;
ALTER TABLE public.assessment_learning_outcome SET SCHEMA replaced;
ALTER TABLE public.takes SET SCHEMA replaced;
ALTER TABLE public.removed_benchmark SET SCHEMA replaced;
ALTER FUNCTION public.add_assessment() SET SCHEMA replaced;
ALTER FUNCTION public.student_enrolls() SET SCHEMA replaced;
DROP VIEW replaced.class_ids;

COMMIT;
