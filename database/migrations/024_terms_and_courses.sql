-- Run this once on an existing database, after 023. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/024_terms_and_courses.sql.
--
-- Terms and courses get their own tables. Courses can be linked to many programs, and can have default
-- learning outcomes (LOs) that are copied into new classes.
--
-- Nothing is guessed. If classes use different names for the same course code, the course gets no name.
-- Each class keeps its own name (see 025), and an admin chooses the right one in the app.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.dismissed_email_notices') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 023 is missing.';
    END IF;
END;
$$;

CREATE TABLE public.terms (
    id integer GENERATED ALWAYS AS IDENTITY,
    academic_year character varying(9) NOT NULL,  -- two years in a row, such as 2026-2027
    semester integer NOT NULL,  -- 1 and 2 are the semesters, and 3 is the summer term
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT terms_pkey PRIMARY KEY (id),
    CONSTRAINT terms_key UNIQUE (academic_year, semester),
    CONSTRAINT terms_check CHECK (
        CASE WHEN academic_year ~ '^[0-9]{4}-[0-9]{4}$' THEN right(academic_year, 4)::integer = left(academic_year, 4)::integer + 1 ELSE false END
        AND semester BETWEEN 1 AND 3
    )
);
INSERT INTO public.terms (academic_year, semester, created_at)
SELECT academic_year, semester, NULL FROM public.offering_schedule ORDER BY 1, 2;
ALTER TABLE public.offering_schedule SET SCHEMA replaced;

CREATE TABLE public.courses (
    id integer GENERATED ALWAYS AS IDENTITY,
    code character varying(10) NOT NULL,
    name character varying(128),  -- empty until an admin chooses between different names
    department_id integer,  -- the one that offers it. Empty until an admin chooses it
    is_ge boolean DEFAULT false NOT NULL,  -- general education, for students of every program
    needs_review boolean DEFAULT false NOT NULL,
    created_by integer,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT courses_pkey PRIMARY KEY (id),
    CONSTRAINT courses_code_check CHECK (code = btrim(code) AND code <> ''),
    CONSTRAINT courses_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT courses_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT,
    CONSTRAINT courses_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX courses_code_key ON public.courses (upper(code));
CREATE INDEX courses_department_idx ON public.courses (department_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.courses FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.courses (code, name, needs_review, created_at, updated_at)
SELECT min(btrim(subject_code)), CASE WHEN count(DISTINCT btrim(subject_name)) = 1 THEN min(btrim(subject_name)) END,
       count(DISTINCT btrim(subject_name)) > 1, NULL, NULL
FROM public.section GROUP BY upper(btrim(subject_code)) ORDER BY 1;

CREATE TABLE public.program_courses (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_id integer NOT NULL,
    course_id integer NOT NULL,
    type character varying(10) NOT NULL,
    curriculum_year integer NOT NULL,  -- the year in which this curriculum started
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT program_courses_pkey PRIMARY KEY (id),
    CONSTRAINT program_courses_key UNIQUE (program_id, course_id, curriculum_year),
    CONSTRAINT program_courses_type_check CHECK (type IN ('major', 'service', 'elective', 'ge')),
    CONSTRAINT program_courses_year_check CHECK (curriculum_year BETWEEN 1950 AND 2100),
    CONSTRAINT program_courses_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE CASCADE,
    CONSTRAINT program_courses_course_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE
);
CREATE INDEX program_courses_course_idx ON public.program_courses (course_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.program_courses FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- The default LOs of a course, and the outcomes they support. A new class gets its own copy
CREATE TABLE public.course_learning_outcomes (
    id integer GENERATED ALWAYS AS IDENTITY,
    course_id integer NOT NULL,
    number integer NOT NULL,
    description text NOT NULL,
    CONSTRAINT course_learning_outcomes_pkey PRIMARY KEY (id),
    CONSTRAINT course_learning_outcomes_number_key UNIQUE (course_id, number),
    CONSTRAINT course_learning_outcomes_text_check CHECK (number >= 1 AND btrim(description) <> ''),
    CONSTRAINT course_learning_outcomes_course_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE
);
CREATE TABLE public.course_learning_outcome_links (
    course_learning_outcome_id integer NOT NULL,
    outcome_id integer NOT NULL,
    CONSTRAINT course_learning_outcome_links_pkey PRIMARY KEY (course_learning_outcome_id, outcome_id),
    CONSTRAINT course_learning_outcome_links_lo_fkey
        FOREIGN KEY (course_learning_outcome_id) REFERENCES public.course_learning_outcomes(id) ON DELETE CASCADE,
    CONSTRAINT course_learning_outcome_links_outcome_fkey FOREIGN KEY (outcome_id) REFERENCES public.outcomes(id) ON DELETE RESTRICT
);
CREATE INDEX course_learning_outcome_links_outcome_idx ON public.course_learning_outcome_links (outcome_id);

COMMIT;
