-- Run this once on an existing database, after 024. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/025_classes.sql.
--
-- Classes and their learning outcomes (LOs) get an ID. A class belongs to a course and a term. It only
-- has its own name if that is different from the name of the course.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.course_learning_outcome_links') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 024 is missing.';
    END IF;
END;
$$;

-- Codes that only differ in capitals are one course now, so two classes could become the same one
DO $$
DECLARE
    same text;
BEGIN
    SELECT string_agg(pair, '; ') INTO same FROM (
        SELECT string_agg(concat_ws(' ', subject_code, section_code, academic_year, 'term', semester), ' and ') AS pair
        FROM public.section GROUP BY upper(btrim(subject_code)), section_code, academic_year, semester HAVING count(*) > 1
    ) AS pairs;
    IF same IS NOT NULL THEN
        RAISE EXCEPTION 'Nothing was changed. These classes would be the same: %', same;
    END IF;
END;
$$;

CREATE TABLE public.classes (
    id integer GENERATED ALWAYS AS IDENTITY,
    course_id integer NOT NULL,
    term_id integer NOT NULL,
    section_code character varying(20) NOT NULL,
    teacher_id integer NOT NULL,
    custom_name character varying(128),  -- only if it is different from the name of the course
    outcome_target smallint DEFAULT 60 NOT NULL,
    grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL,
    has_custom_scale boolean DEFAULT false NOT NULL,  -- true if the teacher chose the scale
    deleted_at timestamp with time zone,  -- a deleted class can be restored
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT classes_pkey PRIMARY KEY (id),
    CONSTRAINT classes_key UNIQUE (course_id, term_id, section_code),
    CONSTRAINT classes_names_check CHECK (btrim(section_code) <> '' AND btrim(custom_name) <> ''),
    CONSTRAINT classes_outcome_target_check CHECK (outcome_target BETWEEN 1 AND 100),
    CONSTRAINT classes_grading_scale_check CHECK (public.is_grading_scale(grading_scale)),
    CONSTRAINT classes_course_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT,
    CONSTRAINT classes_term_fkey FOREIGN KEY (term_id) REFERENCES public.terms(id) ON DELETE RESTRICT,
    CONSTRAINT classes_teacher_fkey FOREIGN KEY (teacher_id) REFERENCES public.users(id) ON DELETE RESTRICT
);
INSERT INTO public.classes (course_id, term_id, section_code, teacher_id, custom_name, outcome_target, grading_scale, has_custom_scale, deleted_at, created_at, updated_at)
SELECT c.id, t.id, s.section_code, s.user_id, CASE WHEN c.name IS DISTINCT FROM btrim(s.subject_name) THEN btrim(s.subject_name) END,
       s.outcome_target, s.grading_scale, s.has_custom_scale, s.deleted_at, NULL, NULL
FROM public.section s JOIN public.courses c ON upper(c.code) = upper(btrim(s.subject_code)) JOIN public.terms t USING (academic_year, semester)
ORDER BY t.id, c.id, s.section_code;
CREATE INDEX classes_teacher_idx ON public.classes (teacher_id);
CREATE INDEX classes_term_idx ON public.classes (term_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.classes FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.learning_outcomes (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    number integer NOT NULL,  -- 1 for LO1
    description text NOT NULL,
    target smallint,  -- empty uses the target of the class
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT learning_outcomes_pkey PRIMARY KEY (id),
    CONSTRAINT learning_outcomes_number_key UNIQUE (class_id, number),
    CONSTRAINT learning_outcomes_class_key UNIQUE (id, class_id),  -- for links that check the class
    CONSTRAINT learning_outcomes_text_check CHECK (number >= 1 AND btrim(description) <> ''),
    CONSTRAINT learning_outcomes_target_check CHECK (target BETWEEN 1 AND 100),
    CONSTRAINT learning_outcomes_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT
);

-- The outcomes of programs or general education that an LO supports
CREATE TABLE public.learning_outcome_links (
    learning_outcome_id integer NOT NULL,
    outcome_id integer NOT NULL,
    CONSTRAINT learning_outcome_links_pkey PRIMARY KEY (learning_outcome_id, outcome_id),
    CONSTRAINT learning_outcome_links_lo_fkey FOREIGN KEY (learning_outcome_id) REFERENCES public.learning_outcomes(id) ON DELETE CASCADE,
    CONSTRAINT learning_outcome_links_outcome_fkey FOREIGN KEY (outcome_id) REFERENCES public.outcomes(id) ON DELETE RESTRICT
);

-- The class of every old key, for this migration and the next one
CREATE VIEW replaced.class_ids AS
SELECT cl.id AS class_id, cl.section_code, upper(c.code) AS subject_code, t.academic_year, t.semester
FROM public.classes cl JOIN public.courses c ON c.id = cl.course_id JOIN public.terms t ON t.id = cl.term_id;

INSERT INTO public.learning_outcomes (class_id, number, description, target, created_at, updated_at)
SELECT k.class_id, l.code, l.description, l.target, NULL, NULL FROM public.learning_outcome l JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (l.section_code, upper(btrim(l.subject_code)), l.academic_year, l.semester)
ORDER BY 1, 2;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.learning_outcomes FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.learning_outcome_links (learning_outcome_id, outcome_id)
SELECT lo.id, l.program_outcome_id FROM public.learning_outcome_link l JOIN replaced.class_ids k
ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (l.section_code, upper(btrim(l.subject_code)), l.academic_year, l.semester)
JOIN public.learning_outcomes lo ON lo.class_id = k.class_id AND lo.number = l.learning_outcome_code;
CREATE INDEX learning_outcome_links_outcome_idx ON public.learning_outcome_links (outcome_id);

ALTER TABLE public.section SET SCHEMA replaced;
ALTER TABLE public.learning_outcome SET SCHEMA replaced;
ALTER TABLE public.learning_outcome_link SET SCHEMA replaced;

COMMIT;
