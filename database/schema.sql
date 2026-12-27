-- Every table of a new, empty database. If you already have a database, run the files in
-- database/migrations instead. tests/test_schema.py checks that both give the same result.
-- docs/database.md explains how the tables belong together.

SET client_encoding = 'UTF8';
SET client_min_messages = warning;

-- A scale is the lowest percentage of each grade: 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75 and 3.00.
-- Each one is lower than the one before it. 5.00 always starts at 0, so there can be no gap or overlap.
CREATE FUNCTION public.is_grading_scale(scale numeric[]) RETURNS boolean
    LANGUAGE sql IMMUTABLE
    AS $$
    SELECT COALESCE(
        array_ndims(scale) = 1 AND array_lower(scale, 1) = 1 AND array_length(scale, 1) = 9
        AND scale[1] <= 100 AND scale[1] > scale[2] AND scale[2] > scale[3] AND scale[3] > scale[4] AND scale[4] > scale[5]
        AND scale[5] > scale[6] AND scale[6] > scale[7] AND scale[7] > scale[8] AND scale[8] > scale[9] AND scale[9] > 0,
        false
    );
$$;

-- Fills in updated_at
CREATE FUNCTION public.set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- ---- Colleges, departments and people

CREATE TABLE public.colleges (
    id integer GENERATED ALWAYS AS IDENTITY,
    code character varying(10) NOT NULL,
    name character varying(128) NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    needs_review boolean DEFAULT false NOT NULL,  -- imported from the catalog, and not checked by an admin yet
    source character varying(500),  -- the official page that it was imported from
    CONSTRAINT colleges_pkey PRIMARY KEY (id),
    CONSTRAINT colleges_code_key UNIQUE (code),
    CONSTRAINT colleges_code_check CHECK (code = upper(btrim(code)) AND code <> ''),
    CONSTRAINT colleges_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT colleges_source_check CHECK (source ~ '^https?://')
);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.colleges FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.departments (
    id integer GENERATED ALWAYS AS IDENTITY,
    college_id integer,  -- empty until an admin chooses it
    name character varying(128) NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    needs_review boolean DEFAULT false NOT NULL,
    source character varying(500),
    CONSTRAINT departments_pkey PRIMARY KEY (id),
    CONSTRAINT departments_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT departments_college_fkey FOREIGN KEY (college_id) REFERENCES public.colleges(id) ON DELETE RESTRICT,
    CONSTRAINT departments_source_check CHECK (source ~ '^https?://')
);
CREATE UNIQUE INDEX departments_name_key ON public.departments (lower(name));
CREATE INDEX departments_college_idx ON public.departments (college_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.departments FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.users (
    id integer GENERATED ALWAYS AS IDENTITY,
    email character varying(255) NOT NULL,
    name character varying(255),
    picture text,
    created_at timestamp with time zone DEFAULT now(),
    role character varying(10) DEFAULT 'teacher' NOT NULL,
    status character varying(10) DEFAULT 'waiting' NOT NULL,
    faculty_id character varying(10),
    department_id integer,
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT users_pkey PRIMARY KEY (id),
    CONSTRAINT users_faculty_id_key UNIQUE (faculty_id),
    CONSTRAINT users_role_check CHECK (role IN ('teacher', 'admin')),
    CONSTRAINT users_status_check CHECK (status IN ('waiting', 'active', 'declined', 'inactive')),
    CONSTRAINT users_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX users_lower_email_key ON public.users (lower(email));
CREATE INDEX users_department_idx ON public.users (department_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.users FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- One row per login. Without it, a login cookie does not work anymore
CREATE TABLE public.login_sessions (
    id character varying(32) NOT NULL,
    user_id integer NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT login_sessions_pkey PRIMARY KEY (id),
    CONSTRAINT login_sessions_user_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);
CREATE INDEX login_sessions_user_idx ON public.login_sessions (user_id);

-- ---- Programs and outcomes

CREATE TABLE public.programs (
    id integer GENERATED ALWAYS AS IDENTITY,
    code character varying(10) NOT NULL,
    name character varying(128),  -- empty until an admin sets it up
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    college_id integer,
    department_id integer,
    needs_review boolean DEFAULT false NOT NULL,
    source character varying(500),
    CONSTRAINT programs_pkey PRIMARY KEY (id),
    CONSTRAINT programs_code_key UNIQUE (code),
    CONSTRAINT programs_code_check CHECK (code = upper(btrim(code)) AND code <> ''),
    CONSTRAINT programs_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT programs_source_check CHECK (source ~ '^https?://'),
    CONSTRAINT programs_college_fkey FOREIGN KEY (college_id) REFERENCES public.colleges(id) ON DELETE RESTRICT,
    CONSTRAINT programs_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT
);
CREATE INDEX programs_college_idx ON public.programs (college_id);
CREATE INDEX programs_department_idx ON public.programs (department_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.programs FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.outcomes (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_id integer,  -- the program of a program outcome (PO). Empty for an outcome of general education (GE)
    code character varying(10) NOT NULL,
    description character varying(500) NOT NULL,
    display_order integer NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    needs_review boolean DEFAULT false NOT NULL,
    source character varying(500),
    CONSTRAINT outcomes_pkey PRIMARY KEY (id),
    CONSTRAINT outcomes_text_check CHECK (btrim(code) <> '' AND btrim(description) <> ''),
    CONSTRAINT outcomes_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE RESTRICT,
    CONSTRAINT outcomes_source_check CHECK (source ~ '^https?://')
);
CREATE UNIQUE INDEX outcomes_code_key ON public.outcomes (program_id, upper(code)) NULLS NOT DISTINCT;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.outcomes FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Codes of deleted outcomes are not used again
CREATE TABLE public.deleted_outcome_codes (
    program_id integer,  -- empty for general education
    code character varying(10) NOT NULL,
    CONSTRAINT deleted_outcome_codes_key UNIQUE NULLS NOT DISTINCT (program_id, code),
    CONSTRAINT deleted_outcome_codes_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE CASCADE
);

-- ---- Students

CREATE TABLE public.students (
    id integer GENERATED ALWAYS AS IDENTITY,
    student_number character varying(10) NOT NULL,  -- the ID from the school, such as 2026-0001
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    year_level integer NOT NULL,
    program_id integer,
    email character varying(255) NOT NULL,
    email_changed_at timestamp with time zone,  -- when an admin or the official list changed it
    needs_review boolean DEFAULT false NOT NULL,
    created_by integer,  -- the teacher who added the student
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT students_pkey PRIMARY KEY (id),
    CONSTRAINT students_number_key UNIQUE (student_number),
    CONSTRAINT students_names_check CHECK (btrim(student_number) <> '' AND btrim(first_name) <> '' AND btrim(last_name) <> ''),
    CONSTRAINT students_email_check CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT students_year_level_check CHECK (year_level BETWEEN 1 AND 9),
    CONSTRAINT students_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE RESTRICT,
    CONSTRAINT students_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX students_lower_email_key ON public.students (lower(email));
CREATE INDEX students_lower_name_idx ON public.students (lower(last_name), lower(first_name));
CREATE INDEX students_program_idx ON public.students (program_id);
CREATE INDEX students_needs_review_idx ON public.students (created_at) WHERE needs_review;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.students FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- A teacher has seen that the email of a student changed
CREATE TABLE public.dismissed_email_notices (
    user_id integer NOT NULL,
    student_id integer NOT NULL,
    email_changed_at timestamp with time zone NOT NULL,
    CONSTRAINT dismissed_email_notices_pkey PRIMARY KEY (user_id, student_id),
    CONSTRAINT dismissed_email_notices_user_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE,
    CONSTRAINT dismissed_email_notices_student_fkey FOREIGN KEY (student_id) REFERENCES public.students(id) ON DELETE CASCADE
);
CREATE INDEX dismissed_email_notices_student_idx ON public.dismissed_email_notices (student_id);

-- ---- Terms and courses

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
    source character varying(500),
    CONSTRAINT courses_pkey PRIMARY KEY (id),
    CONSTRAINT courses_code_check CHECK (code = btrim(code) AND code <> ''),
    CONSTRAINT courses_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT courses_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT,
    CONSTRAINT courses_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id) ON DELETE RESTRICT,
    CONSTRAINT courses_source_check CHECK (source ~ '^https?://')
);
CREATE UNIQUE INDEX courses_code_key ON public.courses (upper(code));
CREATE INDEX courses_department_idx ON public.courses (department_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.courses FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- The courses of a program. GE courses need no row here, because they are for every program
CREATE TABLE public.program_courses (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_id integer NOT NULL,
    course_id integer NOT NULL,
    type character varying(10) NOT NULL,
    curriculum_year integer NOT NULL,  -- the year in which this curriculum started
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    needs_review boolean DEFAULT false NOT NULL,
    source character varying(500),
    CONSTRAINT program_courses_pkey PRIMARY KEY (id),
    CONSTRAINT program_courses_key UNIQUE (program_id, course_id, curriculum_year),
    CONSTRAINT program_courses_type_check CHECK (type IN ('major', 'service', 'elective', 'ge')),
    CONSTRAINT program_courses_year_check CHECK (curriculum_year BETWEEN 1950 AND 2100),
    CONSTRAINT program_courses_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE CASCADE,
    CONSTRAINT program_courses_course_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE,
    CONSTRAINT program_courses_source_check CHECK (source ~ '^https?://')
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

-- ---- Classes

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
    late_percent numeric(5,2) DEFAULT 50 NOT NULL,  -- how much of a class day Late counts
    absence_limit smallint,  -- only for a warning. Empty means no limit
    CONSTRAINT classes_pkey PRIMARY KEY (id),
    CONSTRAINT classes_key UNIQUE (course_id, term_id, section_code),
    CONSTRAINT classes_names_check CHECK (btrim(section_code) <> '' AND btrim(custom_name) <> ''),
    CONSTRAINT classes_outcome_target_check CHECK (outcome_target BETWEEN 1 AND 100),
    CONSTRAINT classes_grading_scale_check CHECK (public.is_grading_scale(grading_scale)),
    CONSTRAINT classes_late_percent_check CHECK (late_percent BETWEEN 0 AND 100),
    CONSTRAINT classes_absence_limit_check CHECK (absence_limit > 0),
    CONSTRAINT classes_course_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE RESTRICT,
    CONSTRAINT classes_term_fkey FOREIGN KEY (term_id) REFERENCES public.terms(id) ON DELETE RESTRICT,
    CONSTRAINT classes_teacher_fkey FOREIGN KEY (teacher_id) REFERENCES public.users(id) ON DELETE RESTRICT
);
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
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.learning_outcomes FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- The outcomes of programs or general education that an LO supports
CREATE TABLE public.learning_outcome_links (
    learning_outcome_id integer NOT NULL,
    outcome_id integer NOT NULL,
    CONSTRAINT learning_outcome_links_pkey PRIMARY KEY (learning_outcome_id, outcome_id),
    CONSTRAINT learning_outcome_links_lo_fkey FOREIGN KEY (learning_outcome_id) REFERENCES public.learning_outcomes(id) ON DELETE CASCADE,
    CONSTRAINT learning_outcome_links_outcome_fkey FOREIGN KEY (outcome_id) REFERENCES public.outcomes(id) ON DELETE RESTRICT
);
CREATE INDEX learning_outcome_links_outcome_idx ON public.learning_outcome_links (outcome_id);

-- ---- Enrollments, assessments and scores

CREATE TABLE public.enrollments (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    student_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),  -- when the student was added here, not when they joined the class
    joined_on date,  -- only for a student who joined the class late. Empty is from the start
    CONSTRAINT enrollments_pkey PRIMARY KEY (id),
    CONSTRAINT enrollments_key UNIQUE (class_id, student_id),
    CONSTRAINT enrollments_class_key UNIQUE (id, class_id),  -- for scores, which check the class
    CONSTRAINT enrollments_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT,
    CONSTRAINT enrollments_student_fkey FOREIGN KEY (student_id) REFERENCES public.students(id) ON DELETE RESTRICT
);
CREATE INDEX enrollments_student_idx ON public.enrollments (student_id);

-- How a class is graded. Every assessment is in one of its categories
CREATE TABLE public.grade_categories (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    name character varying(100) NOT NULL,
    weight numeric NOT NULL,  -- 0.25 is 25%. The app keeps the total of a class at 100%, or at what it was before categories
    counting character varying(10) DEFAULT 'points' NOT NULL,  -- how its assessments count: by points, or equally
    display_order integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    is_attendance boolean DEFAULT false NOT NULL,  -- its result comes from attendance, and it has no assessments
    CONSTRAINT grade_categories_pkey PRIMARY KEY (id),
    CONSTRAINT grade_categories_class_key UNIQUE (id, class_id),  -- for assessments, which check the class
    CONSTRAINT grade_categories_values_check CHECK (btrim(name) <> '' AND weight > 0 AND counting IN ('points', 'equal')),
    CONSTRAINT grade_categories_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX grade_categories_name_key ON public.grade_categories (class_id, lower(name));
CREATE UNIQUE INDEX grade_categories_attendance_key ON public.grade_categories (class_id) WHERE is_attendance;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.grade_categories FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.assessments (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    title character varying(100) NOT NULL,
    description character varying(128) NOT NULL,
    type character varying(50) NOT NULL,
    date_given date NOT NULL,
    max_score integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    category_id integer NOT NULL,
    is_counted boolean DEFAULT true NOT NULL,  -- if not, it affects no grade and no outcome
    CONSTRAINT assessments_pkey PRIMARY KEY (id),
    CONSTRAINT assessments_title_key UNIQUE (class_id, title),
    CONSTRAINT assessments_class_key UNIQUE (id, class_id),  -- for scores, which check the class
    CONSTRAINT assessments_names_check CHECK (btrim(title) <> '' AND btrim(type) <> ''),
    CONSTRAINT assessments_values_check CHECK (max_score > 0),
    CONSTRAINT assessments_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT,
    CONSTRAINT assessments_category_fkey FOREIGN KEY (category_id, class_id) REFERENCES public.grade_categories(id, class_id) ON DELETE RESTRICT
);
CREATE INDEX assessments_category_idx ON public.assessments (category_id);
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
CREATE INDEX scores_assessment_idx ON public.scores (assessment_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.scores FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- A class day. A class can have several on the same day, with different labels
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

-- ---- Settings and history

CREATE TABLE public.school_settings (
    id boolean DEFAULT true NOT NULL,
    grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL,
    can_customize_scale boolean DEFAULT true NOT NULL,
    CONSTRAINT school_settings_pkey PRIMARY KEY (id),
    CONSTRAINT school_settings_one_row_check CHECK (id),
    CONSTRAINT school_settings_grading_scale_check CHECK (public.is_grading_scale(grading_scale))
);
INSERT INTO public.school_settings DEFAULT VALUES;

-- Who changed what. user_id has no foreign key, so the history never depends on an account
CREATE TABLE public.change_log (
    id integer GENERATED ALWAYS AS IDENTITY,
    changed_at timestamp with time zone DEFAULT now() NOT NULL,
    changed_by character varying(255) NOT NULL,
    user_id integer,
    computer_user character varying(255),
    action character varying(50) NOT NULL,
    target character varying(255) NOT NULL,
    changes jsonb NOT NULL,
    CONSTRAINT change_log_pkey PRIMARY KEY (id),
    CONSTRAINT change_log_source_check CHECK ((user_id IS NULL) <> (computer_user IS NULL))
);
CREATE FUNCTION public.keep_change_log() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    RAISE EXCEPTION 'The change log cannot be edited or deleted.';
END;
$$;
CREATE TRIGGER keep_change_log BEFORE UPDATE OR DELETE OR TRUNCATE ON public.change_log
    FOR EACH STATEMENT EXECUTE FUNCTION public.keep_change_log();

-- What migrations removed, so a rollback can bring it back. The app does not use it
CREATE TABLE public.removed_data (
    source character varying(50) NOT NULL,  -- the table it comes from
    data jsonb NOT NULL,
    removed_at timestamp with time zone DEFAULT now() NOT NULL
);
