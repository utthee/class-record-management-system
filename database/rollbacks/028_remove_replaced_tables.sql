-- Undoes migration 028. The old tables are made again and filled with what the new ones have now, so
-- nothing that was saved since is lost. The other rollbacks from 027 to 021 then put them back.
--
-- The older tables have no place for a program without a name. Its students keep the code.

BEGIN;

CREATE SCHEMA replaced;

CREATE TABLE replaced.program (
    code character varying(10) NOT NULL,
    name character varying(128) NOT NULL,
    CONSTRAINT program_pkey PRIMARY KEY (code),
    CONSTRAINT program_code_check CHECK (code = upper(btrim(code)) AND code <> ''),
    CONSTRAINT program_name_check CHECK (btrim(name) <> '')
);
CREATE TABLE replaced.program_outcome (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    description character varying(500) NOT NULL,
    display_order integer NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT program_outcome_pkey PRIMARY KEY (id),
    CONSTRAINT program_outcome_program_fkey FOREIGN KEY (program_code) REFERENCES replaced.program(code) ON DELETE CASCADE,
    CONSTRAINT program_outcome_text_check CHECK (btrim(code) <> '' AND btrim(description) <> '')
);
CREATE TABLE replaced.deleted_outcome_code (
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    CONSTRAINT deleted_outcome_code_pkey PRIMARY KEY (program_code, code),
    CONSTRAINT deleted_outcome_code_program_fkey FOREIGN KEY (program_code) REFERENCES replaced.program(code) ON DELETE CASCADE
);
CREATE TABLE replaced.students (
    student_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    year_level integer NOT NULL,
    program_code character varying(10),
    email character varying(255) NOT NULL,
    email_changed_at timestamp with time zone,
    needs_review boolean DEFAULT false NOT NULL,
    added_by integer,
    added_at timestamp with time zone,
    CONSTRAINT students_names_check CHECK (btrim(student_id) <> '' AND btrim(first_name) <> '' AND btrim(last_name) <> ''),
    CONSTRAINT students_email_check CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT students_year_level_check CHECK (year_level BETWEEN 1 AND 9)
);
ALTER TABLE replaced.students
    ADD CONSTRAINT students_pkey PRIMARY KEY (student_id);
CREATE TABLE replaced.dismissed_email_notice (
    user_id integer NOT NULL,
    student_id character varying(10) NOT NULL,
    email_changed_at timestamp with time zone NOT NULL,
    CONSTRAINT dismissed_email_notice_pkey PRIMARY KEY (user_id, student_id),
    CONSTRAINT dismissed_email_notice_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE,
    CONSTRAINT dismissed_email_notice_student_id_fkey FOREIGN KEY (student_id) REFERENCES replaced.students(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
);
CREATE TABLE replaced.offering_schedule (
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    -- Two years in a row, such as 2026-2027. 1 and 2 are the semesters, and 3 is the summer term
    CONSTRAINT offering_schedule_term_check CHECK (
        CASE WHEN academic_year ~ '^[0-9]{4}-[0-9]{4}$' THEN right(academic_year, 4)::integer = left(academic_year, 4)::integer + 1 ELSE false END
        AND semester BETWEEN 1 AND 3
    )
);
ALTER TABLE replaced.offering_schedule
    ADD CONSTRAINT offering_schedule_pkey PRIMARY KEY (academic_year, semester);
CREATE TABLE replaced.section (
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    subject_name character varying(128) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    user_id integer NOT NULL,
    deleted_at timestamp with time zone,
    outcome_target smallint DEFAULT 60 NOT NULL,
    grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL,
    has_custom_scale boolean DEFAULT false NOT NULL,  -- true if the teacher chose the scale
    CONSTRAINT section_grading_scale_check CHECK (public.is_grading_scale(grading_scale)),
    CONSTRAINT section_outcome_target_check CHECK (outcome_target BETWEEN 1 AND 100),
    CONSTRAINT section_names_check CHECK (btrim(section_code) <> '' AND btrim(subject_code) <> '' AND btrim(subject_name) <> '')
);
ALTER TABLE replaced.section
    ADD CONSTRAINT section_pkey PRIMARY KEY (section_code, subject_code, academic_year, semester);
CREATE TABLE replaced.learning_outcome (
    code integer NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    description text NOT NULL,
    subject_code character varying(10) NOT NULL,
    target smallint,
    CONSTRAINT learning_outcome_target_check CHECK (target BETWEEN 1 AND 100),
    CONSTRAINT learning_outcome_text_check CHECK (code >= 1 AND btrim(description) <> '')
);
ALTER TABLE replaced.learning_outcome
    ADD CONSTRAINT learning_outcome_pkey PRIMARY KEY (subject_code, code, section_code, academic_year, semester);
CREATE TABLE replaced.learning_outcome_link (
    learning_outcome_code integer NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    program_outcome_id integer NOT NULL,
    CONSTRAINT learning_outcome_link_pkey
        PRIMARY KEY (section_code, subject_code, academic_year, semester, learning_outcome_code, program_outcome_id),
    CONSTRAINT learning_outcome_link_learning_outcome_fkey
        FOREIGN KEY (learning_outcome_code, section_code, academic_year, semester, subject_code)
        REFERENCES replaced.learning_outcome(code, section_code, academic_year, semester, subject_code)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT learning_outcome_link_program_outcome_fkey
        FOREIGN KEY (program_outcome_id) REFERENCES replaced.program_outcome(id) ON DELETE RESTRICT
);
CREATE TABLE replaced.enrolls (
    student_id character varying(10) NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL
);
ALTER TABLE replaced.enrolls
    ADD CONSTRAINT enrolls_pkey PRIMARY KEY (student_id, section_code, subject_code, academic_year, semester);
CREATE TABLE replaced.assessment (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    max_score integer NOT NULL,
    date_taken date NOT NULL,
    description character varying(128) NOT NULL,
    type character varying(50) NOT NULL,
    weight numeric NOT NULL,  -- 0.25 is 25%
    CONSTRAINT assessment_values_check CHECK (max_score > 0 AND weight > 0 AND weight <= 1),
    CONSTRAINT assessment_names_check CHECK (btrim(title) <> '' AND btrim(type) <> '')
);
ALTER TABLE replaced.assessment
    ADD CONSTRAINT assessment_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code);
CREATE TABLE replaced.assessment_learning_outcome (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    learning_outcome_code integer NOT NULL
);
ALTER TABLE replaced.assessment_learning_outcome
    ADD CONSTRAINT assessment_learning_outcome_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code, learning_outcome_code);
CREATE TABLE replaced.takes (
    student_id character varying(10) NOT NULL,
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    score numeric,  -- empty means "not scored yet"
    needs_review boolean DEFAULT false NOT NULL,
    CONSTRAINT takes_score_check CHECK (score >= 0 AND score < 'Infinity'),
    CONSTRAINT takes_needs_review_check CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0))
);
ALTER TABLE replaced.takes
    ADD CONSTRAINT takes_pkey PRIMARY KEY (student_id, title, section_code, academic_year, semester, subject_code);
CREATE TABLE replaced.removed_benchmark (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    benchmark real NOT NULL,
    CONSTRAINT removed_benchmark_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code),
    CONSTRAINT removed_benchmark_assessment_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code)
        REFERENCES replaced.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE
);

INSERT INTO replaced.program (code, name) SELECT code, name FROM public.programs WHERE name IS NOT NULL;
INSERT INTO replaced.program_outcome (id, program_code, code, description, display_order, is_active) OVERRIDING SYSTEM VALUE
SELECT o.id, p.code, o.code, o.description, o.display_order, o.is_active FROM public.outcomes o JOIN public.programs p ON p.id = o.program_id;
SELECT setval('replaced.program_outcome_id_seq', COALESCE(max(id), 1), count(*) > 0) FROM replaced.program_outcome;
INSERT INTO replaced.deleted_outcome_code (program_code, code)
SELECT p.code, d.code FROM public.deleted_outcome_codes d JOIN public.programs p ON p.id = d.program_id;

INSERT INTO replaced.students (student_id, first_name, last_name, year_level, program_code, email, email_changed_at, needs_review, added_by, added_at)
SELECT s.student_number, s.first_name, s.last_name, s.year_level, p.code, s.email, s.email_changed_at, s.needs_review, s.created_by, CASE WHEN s.created_by IS NOT NULL THEN s.created_at END
FROM public.students s LEFT JOIN public.programs p ON p.id = s.program_id;
INSERT INTO replaced.dismissed_email_notice (user_id, student_id, email_changed_at)
SELECT d.user_id, s.student_number, d.email_changed_at FROM public.dismissed_email_notices d JOIN public.students s ON s.id = d.student_id;

INSERT INTO replaced.offering_schedule (academic_year, semester) SELECT academic_year, semester FROM public.terms;

CREATE TEMPORARY TABLE class_keys ON COMMIT DROP AS
SELECT cl.id AS class_id, cl.section_code, c.code AS subject_code, t.academic_year, t.semester
FROM public.classes cl JOIN public.courses c ON c.id = cl.course_id JOIN public.terms t ON t.id = cl.term_id;

INSERT INTO replaced.section (section_code, subject_code, subject_name, academic_year, semester, user_id, deleted_at, outcome_target, grading_scale, has_custom_scale)
SELECT k.section_code, k.subject_code, COALESCE(cl.custom_name, c.name, c.code), k.academic_year, k.semester, cl.teacher_id, cl.deleted_at, cl.outcome_target, cl.grading_scale, cl.has_custom_scale
FROM public.classes cl JOIN class_keys k ON k.class_id = cl.id JOIN public.courses c ON c.id = cl.course_id;
INSERT INTO replaced.learning_outcome (code, section_code, academic_year, semester, description, subject_code, target)
SELECT lo.number, k.section_code, k.academic_year, k.semester, lo.description, k.subject_code, lo.target FROM public.learning_outcomes lo JOIN class_keys k USING (class_id);
INSERT INTO replaced.learning_outcome_link (learning_outcome_code, section_code, subject_code, academic_year, semester, program_outcome_id)
SELECT lo.number, k.section_code, k.subject_code, k.academic_year, k.semester, l.outcome_id
FROM public.learning_outcome_links l JOIN public.learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN class_keys k USING (class_id)
JOIN public.outcomes o ON o.id = l.outcome_id AND o.program_id IS NOT NULL;

INSERT INTO replaced.enrolls (student_id, section_code, subject_code, academic_year, semester)
SELECT s.student_number, k.section_code, k.subject_code, k.academic_year, k.semester
FROM public.enrollments e JOIN class_keys k USING (class_id) JOIN public.students s ON s.id = e.student_id;
INSERT INTO replaced.assessment (title, section_code, academic_year, semester, subject_code, max_score, date_taken, description, type, weight)
SELECT a.title, k.section_code, k.academic_year, k.semester, k.subject_code, a.max_score, a.date_given, a.description, a.type, a.weight
FROM public.assessments a JOIN class_keys k USING (class_id);
INSERT INTO replaced.assessment_learning_outcome (title, section_code, academic_year, semester, subject_code, learning_outcome_code)
SELECT a.title, k.section_code, k.academic_year, k.semester, k.subject_code, lo.number
FROM public.assessment_learning_outcomes l JOIN public.assessments a ON a.id = l.assessment_id
JOIN public.learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN class_keys k ON k.class_id = l.class_id;
INSERT INTO replaced.takes (student_id, title, section_code, academic_year, semester, subject_code, score, needs_review)
SELECT s.student_number, a.title, k.section_code, k.academic_year, k.semester, k.subject_code, sc.score, sc.needs_review
FROM public.scores sc JOIN class_keys k USING (class_id) JOIN public.assessments a ON a.id = sc.assessment_id
JOIN public.enrollments e ON e.id = sc.enrollment_id JOIN public.students s ON s.id = e.student_id;
INSERT INTO replaced.removed_benchmark (title, section_code, academic_year, semester, subject_code, benchmark)
SELECT a.title, k.section_code, k.academic_year, k.semester, k.subject_code, (r.data ->> 'benchmark')::real
FROM public.removed_data r JOIN public.assessments a ON a.id = (r.data ->> 'assessment_id')::integer JOIN class_keys k USING (class_id)
WHERE r.source = 'removed_benchmark';

ALTER TABLE replaced.assessment_learning_outcome
    ADD CONSTRAINT assessment_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES replaced.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.enrolls
    ADD CONSTRAINT enrolls_section_fkey FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES replaced.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.learning_outcome
    ADD CONSTRAINT learning_outcome_fk FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES replaced.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.assessment_learning_outcome
    ADD CONSTRAINT learning_outcome_fkey FOREIGN KEY (learning_outcome_code, section_code, academic_year, semester, subject_code) REFERENCES replaced.learning_outcome(code, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.section
    ADD CONSTRAINT offering_sched_fkey FOREIGN KEY (academic_year, semester) REFERENCES replaced.offering_schedule(academic_year, semester);
ALTER TABLE replaced.assessment
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, academic_year, semester, subject_code) REFERENCES replaced.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.section
    ADD CONSTRAINT section_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);
ALTER TABLE replaced.enrolls
    ADD CONSTRAINT students_fkey FOREIGN KEY (student_id) REFERENCES replaced.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.takes
    ADD CONSTRAINT takes_enrolls_fkey FOREIGN KEY (student_id, section_code, subject_code, academic_year, semester) REFERENCES replaced.enrolls(student_id, section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.takes
    ADD CONSTRAINT takes_title_section_code_academic_year_semester_subject_co_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES replaced.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE replaced.students
    ADD CONSTRAINT students_added_by_fkey FOREIGN KEY (added_by) REFERENCES public.users(id);
CREATE UNIQUE INDEX program_outcome_code_key ON replaced.program_outcome (program_code, upper(code));
CREATE INDEX learning_outcome_link_program_outcome_idx ON replaced.learning_outcome_link (program_outcome_id);
CREATE UNIQUE INDEX students_lower_email_key ON replaced.students (lower(email));
CREATE INDEX students_lower_name_idx ON replaced.students (lower(last_name), lower(first_name));
CREATE INDEX students_program_idx ON replaced.students (program_code);
CREATE INDEX students_needs_review_idx ON replaced.students (added_at) WHERE needs_review;
CREATE INDEX enrolls_section_idx ON replaced.enrolls (section_code, subject_code, academic_year, semester);
CREATE INDEX assessment_section_idx ON replaced.assessment (section_code, subject_code, academic_year, semester);
CREATE INDEX takes_assessment_idx ON replaced.takes (section_code, subject_code, academic_year, semester, title);
CREATE INDEX section_user_idx ON replaced.section (user_id);

CREATE FUNCTION replaced.add_assessment() RETURNS trigger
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
CREATE FUNCTION replaced.student_enrolls() RETURNS trigger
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
CREATE TRIGGER after_add_assessment AFTER INSERT ON replaced.assessment FOR EACH ROW EXECUTE FUNCTION replaced.add_assessment();
CREATE TRIGGER after_student_enrolls AFTER INSERT ON replaced.enrolls FOR EACH ROW EXECUTE FUNCTION replaced.student_enrolls();

COMMIT;
