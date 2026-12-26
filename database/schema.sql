-- Table structure for a new, empty database. If you already have a database,
-- run the files in database/migrations instead.

--
-- PostgreSQL database dump
--

-- Started on 2026-12-26 18:29:33

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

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

--
-- TOC entry 230 (class 1255 OID 57636)
-- Name: add_assessment(); Type: FUNCTION; Schema: public; Owner: postgres
--

CREATE FUNCTION public.add_assessment() RETURNS trigger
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

--
-- TOC entry 229 (class 1255 OID 57634)
-- Name: student_enrolls(); Type: FUNCTION; Schema: public; Owner: postgres
--

CREATE FUNCTION public.student_enrolls() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
  INSERT INTO takes (student_id, title, section_code, academic_year, semester, subject_code)
	SELECT NEW.student_id, title, section_code, academic_year, semester, subject_code
	FROM assessment
	WHERE
	section_code = NEW.section_code AND
	academic_year = NEW.academic_year AND
	semester = NEW.semester AND
	subject_code = NEW.subject_code;

  RETURN NULL;
END;
$$;

--
-- TOC entry 231 (class 1255 OID 57638)
-- Name: unenroll_student(); Type: FUNCTION; Schema: public; Owner: postgres
--

CREATE FUNCTION public.unenroll_student() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
  DELETE FROM takes WHERE
  student_id = OLD.student_id AND
  section_code = OLD.section_code AND
  subject_code = OLD.subject_code AND
  academic_year = OLD.academic_year AND
  semester = OLD.semester;
  RETURN OLD;
END;
$$;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 223 (class 1259 OID 57495)
-- Name: assessment; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assessment (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    max_score integer NOT NULL,
    date_taken date NOT NULL,
    description character varying(128) NOT NULL,
    type character varying(50) NOT NULL,
    weight real NOT NULL,
    CONSTRAINT assessment_values_check
        CHECK (max_score > 0 AND weight > 0 AND weight <= 1)
);

--
-- TOC entry 222 (class 1259 OID 57485)
-- Name: assessment_group; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assessment_group (
    group_title character varying(20) NOT NULL,
    section_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    weight real NOT NULL
);

--
-- TOC entry 225 (class 1259 OID 57517)
-- Name: assessment_learning_outcome; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assessment_learning_outcome (
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    learning_outcome_code integer NOT NULL
);

--
-- TOC entry 227 (class 1259 OID 57581)
-- Name: enrolls; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.enrolls (
    student_id character varying(10) NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    grade double precision
);

--
-- TOC entry 218 (class 1259 OID 49159)
-- Name: faculty; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.faculty (
    faculty_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL
);

--
-- TOC entry 224 (class 1259 OID 57505)
-- Name: learning_outcome; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.learning_outcome (
    code integer NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    description text NOT NULL,
    subject_code character varying(10) NOT NULL,
    target smallint,
    CONSTRAINT learning_outcome_target_check CHECK (target BETWEEN 1 AND 100)
);

--
-- TOC entry 217 (class 1259 OID 49156)
-- Name: offering_schedule; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.offering_schedule (
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL
);

--
-- TOC entry 221 (class 1259 OID 57470)
-- Name: section; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.section (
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
    CONSTRAINT section_outcome_target_check CHECK (outcome_target BETWEEN 1 AND 100)
);

--
-- TOC entry 226 (class 1259 OID 57532)
-- Name: students; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.students (
    student_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    year_level integer NOT NULL,
    program_code character varying(10),
    email character varying(255) NOT NULL,
    email_changed_at timestamp with time zone,
    needs_review boolean DEFAULT false NOT NULL,
    added_by integer,
    added_at timestamp with time zone
);

--
-- TOC entry 228 (class 1259 OID 57596)
-- Name: takes; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.takes (
    student_id character varying(10) NOT NULL,
    title character varying(100) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(20) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    score real,
    needs_review boolean DEFAULT false NOT NULL,
    CONSTRAINT takes_score_check CHECK (score >= 0 AND score < 'Infinity'),
    CONSTRAINT takes_needs_review_check CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0))
);

--
-- TOC entry 220 (class 1259 OID 49230)
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying(255) NOT NULL,
    name character varying(255),
    picture text,
    created_at timestamp without time zone DEFAULT now(),
    role character varying(10) DEFAULT 'teacher' NOT NULL,
    status character varying(10) DEFAULT 'waiting' NOT NULL,
    faculty_id character varying(10),
    department character varying(100),
    CONSTRAINT users_role_check CHECK (role IN ('teacher', 'admin')),
    CONSTRAINT users_status_check CHECK (status IN ('waiting', 'active', 'declined', 'inactive')),
    CONSTRAINT users_faculty_id_key UNIQUE (faculty_id)
);

--
-- TOC entry 219 (class 1259 OID 49229)
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- TOC entry 4979 (class 0 OID 0)
-- Dependencies: 219
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;

--
-- TOC entry 4785 (class 2604 OID 49233)
-- Name: users id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);

--
-- TOC entry 4799 (class 2606 OID 57489)
-- Name: assessment_group assessment_group_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment_group
    ADD CONSTRAINT assessment_group_pkey PRIMARY KEY (group_title, section_code, academic_year, semester, subject_code);

--
-- TOC entry 4805 (class 2606 OID 57521)
-- Name: assessment_learning_outcome assessment_learning_outcome_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT assessment_learning_outcome_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code, learning_outcome_code);

--
-- TOC entry 4801 (class 2606 OID 57499)
-- Name: assessment assessment_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment
    ADD CONSTRAINT assessment_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code);

--
-- TOC entry 4811 (class 2606 OID 57585)
-- Name: enrolls enrolls_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT enrolls_pkey PRIMARY KEY (student_id, section_code, subject_code, academic_year, semester);

--
-- TOC entry 4791 (class 2606 OID 49185)
-- Name: faculty faculty_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.faculty
    ADD CONSTRAINT faculty_pkey PRIMARY KEY (faculty_id);

--
-- TOC entry 4803 (class 2606 OID 57511)
-- Name: learning_outcome learning_outcome_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.learning_outcome
    ADD CONSTRAINT learning_outcome_pkey PRIMARY KEY (subject_code, code, section_code, academic_year, semester);

--
-- TOC entry 4789 (class 2606 OID 49192)
-- Name: offering_schedule offering_schedule_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.offering_schedule
    ADD CONSTRAINT offering_schedule_pkey PRIMARY KEY (academic_year, semester);

--
-- TOC entry 4797 (class 2606 OID 57474)
-- Name: section section_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT section_pkey PRIMARY KEY (section_code, subject_code, academic_year, semester);

--
-- TOC entry 4807 (class 2606 OID 57538)
-- Name: students students_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_email_key UNIQUE (email);

--
-- TOC entry 4809 (class 2606 OID 57536)
-- Name: students students_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_pkey PRIMARY KEY (student_id);

--
-- TOC entry 4813 (class 2606 OID 57600)
-- Name: takes takes_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_pkey PRIMARY KEY (student_id, title, section_code, academic_year, semester, subject_code);

--
-- TOC entry 4793 (class 2606 OID 49240)
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);

--
-- TOC entry 4795 (class 2606 OID 49238)
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

--
-- TOC entry 4826 (class 2620 OID 57637)
-- Name: assessment after_add_assessment; Type: TRIGGER; Schema: public; Owner: postgres
--

CREATE TRIGGER after_add_assessment AFTER INSERT ON public.assessment FOR EACH ROW EXECUTE FUNCTION public.add_assessment();

--
-- TOC entry 4827 (class 2620 OID 57635)
-- Name: enrolls after_student_enrolls; Type: TRIGGER; Schema: public; Owner: postgres
--

CREATE TRIGGER after_student_enrolls AFTER INSERT ON public.enrolls FOR EACH ROW EXECUTE FUNCTION public.student_enrolls();

--
-- TOC entry 4828 (class 2620 OID 57639)
-- Name: enrolls before_unenroll_student; Type: TRIGGER; Schema: public; Owner: postgres
--

CREATE TRIGGER before_unenroll_student BEFORE DELETE ON public.enrolls FOR EACH ROW EXECUTE FUNCTION public.unenroll_student();

--
-- TOC entry 4819 (class 2606 OID 57522)
-- Name: assessment_learning_outcome assessment_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT assessment_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES public.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4821 (class 2606 OID 57629)
-- Name: enrolls enrolls_section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT enrolls_section_fkey FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4818 (class 2606 OID 57512)
-- Name: learning_outcome learning_outcome_fk; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.learning_outcome
    ADD CONSTRAINT learning_outcome_fk FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4820 (class 2606 OID 57527)
-- Name: assessment_learning_outcome learning_outcome_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT learning_outcome_fkey FOREIGN KEY (learning_outcome_code, section_code, academic_year, semester, subject_code) REFERENCES public.learning_outcome(code, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4814 (class 2606 OID 57480)
-- Name: section offering_sched_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT offering_sched_fkey FOREIGN KEY (academic_year, semester) REFERENCES public.offering_schedule(academic_year, semester);

--
-- TOC entry 4816 (class 2606 OID 57490)
-- Name: assessment_group section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment_group
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, academic_year, semester, subject_code) REFERENCES public.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4822 (class 2606 OID 57591)
-- Name: enrolls section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4817 (class 2606 OID 57623)
-- Name: assessment section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assessment
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, academic_year, semester, subject_code) REFERENCES public.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4815 (class 2606 OID 57613)
-- Name: section section_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT section_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

--
-- TOC entry 4823 (class 2606 OID 57586)
-- Name: enrolls students_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT students_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4824 (class 2606 OID 57601)
-- Name: takes takes_student_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- TOC entry 4825 (class 2606 OID 57606)
-- Name: takes takes_title_section_code_academic_year_semester_subject_co_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_title_section_code_academic_year_semester_subject_co_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES public.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

-- One row per active login. Signing out deletes it.
CREATE TABLE public.login_session (
    id character varying(32) NOT NULL,
    user_id integer NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    CONSTRAINT login_session_pkey PRIMARY KEY (id),
    CONSTRAINT login_session_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);

-- The same email in upper and lower case is one account.
CREATE UNIQUE INDEX users_lower_email_key ON public.users (lower(email));

-- Every admin action and maintainer command. There are no foreign keys, so the
-- history stays when a user or student changes.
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

-- Which email change a teacher has already seen. A later change of the same
-- student has a newer date, so its notice is shown again.
CREATE TABLE public.dismissed_email_notice (
    user_id integer NOT NULL,
    student_id character varying(10) NOT NULL,
    email_changed_at timestamp with time zone NOT NULL,
    CONSTRAINT dismissed_email_notice_pkey PRIMARY KEY (user_id, student_id),
    CONSTRAINT dismissed_email_notice_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE,
    CONSTRAINT dismissed_email_notice_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
);

-- A program is saved together with its first outcome. Codes used by students that
-- are not in this table are shown to admins as programs that need setup.
CREATE TABLE public.program (
    code character varying(10) NOT NULL,
    name character varying(128) NOT NULL,
    CONSTRAINT program_pkey PRIMARY KEY (code),
    CONSTRAINT program_code_check CHECK (code = upper(btrim(code)) AND code <> '')
);

CREATE TABLE public.program_outcome (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    description character varying(500) NOT NULL,
    display_order integer NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT program_outcome_pkey PRIMARY KEY (id),
    CONSTRAINT program_outcome_program_fkey FOREIGN KEY (program_code) REFERENCES public.program(code) ON DELETE CASCADE,
    CONSTRAINT program_outcome_text_check CHECK (btrim(code) <> '' AND btrim(description) <> '')
);
CREATE UNIQUE INDEX program_outcome_code_key ON public.program_outcome (program_code, upper(code));

-- The learning outcomes of a class that support a program outcome. An outcome that
-- is used here can't be deleted.
CREATE TABLE public.learning_outcome_link (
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
        REFERENCES public.learning_outcome(code, section_code, academic_year, semester, subject_code)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT learning_outcome_link_program_outcome_fkey
        FOREIGN KEY (program_outcome_id) REFERENCES public.program_outcome(id) ON DELETE RESTRICT
);
CREATE INDEX learning_outcome_link_program_outcome_idx ON public.learning_outcome_link (program_outcome_id);

-- Codes of deleted program outcomes, in capitals. They are never used again in the same program.
CREATE TABLE public.deleted_outcome_code (
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    CONSTRAINT deleted_outcome_code_pkey PRIMARY KEY (program_code, code),
    CONSTRAINT deleted_outcome_code_program_fkey FOREIGN KEY (program_code) REFERENCES public.program(code) ON DELETE CASCADE
);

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

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_added_by_fkey FOREIGN KEY (added_by) REFERENCES public.users(id);
-- To find the same email or name quickly, also with many students
CREATE INDEX students_lower_email_idx ON public.students (lower(email));
CREATE INDEX students_lower_name_idx ON public.students (lower(last_name), lower(first_name));
CREATE INDEX students_program_idx ON public.students (program_code);
CREATE INDEX students_needs_review_idx ON public.students (added_at) WHERE needs_review;

-- Completed on 2026-12-26 18:29:33

--
-- PostgreSQL database dump complete
--

-- Settings of the whole school. There is always exactly one row
CREATE TABLE public.school_setting (
    id boolean DEFAULT true NOT NULL,
    grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL,
    can_customize_scale boolean DEFAULT true NOT NULL,
    CONSTRAINT school_setting_pkey PRIMARY KEY (id),
    CONSTRAINT school_setting_one_row_check CHECK (id),
    CONSTRAINT school_setting_grading_scale_check CHECK (public.is_grading_scale(grading_scale))
);
INSERT INTO public.school_setting DEFAULT VALUES;
