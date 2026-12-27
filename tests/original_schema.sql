-- The structure of the first database, before any migration. It has no data. test_schema.py runs every
-- migration on it, and compares the result with schema.sql.

--

--
-- Name: add_assessment(); Type: FUNCTION; Schema: public; Owner: -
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
-- Name: student_enrolls(); Type: FUNCTION; Schema: public; Owner: -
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
-- Name: unenroll_student(); Type: FUNCTION; Schema: public; Owner: -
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

--
-- Name: assessment; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.assessment (
    title character varying(20) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    max_score integer NOT NULL,
    date_taken date NOT NULL,
    benchmark real NOT NULL,
    description character varying(128) NOT NULL,
    type character varying(50) NOT NULL,
    weight real NOT NULL
);

--
-- Name: assessment_group; Type: TABLE; Schema: public; Owner: -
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
-- Name: assessment_learning_outcome; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.assessment_learning_outcome (
    title character varying(20) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    learning_outcome_code integer NOT NULL
);

--
-- Name: enrolls; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.enrolls (
    student_id character varying(10) NOT NULL,
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    grade double precision NOT NULL
);

--
-- Name: faculty; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.faculty (
    faculty_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL
);

--
-- Name: learning_outcome; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.learning_outcome (
    code integer NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    description text NOT NULL,
    subject_code character varying(10) NOT NULL
);

--
-- Name: offering_schedule; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.offering_schedule (
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL
);

--
-- Name: section; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.section (
    section_code character varying(20) NOT NULL,
    subject_code character varying(10) NOT NULL,
    subject_name character varying(128) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    user_id integer NOT NULL
);

--
-- Name: students; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.students (
    student_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    year_level integer NOT NULL,
    program_code character varying(10),
    email character varying(255) NOT NULL
);

--
-- Name: takes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.takes (
    student_id character varying(10) NOT NULL,
    title character varying(20) NOT NULL,
    section_code character varying(20) NOT NULL,
    academic_year character varying(20) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    score real DEFAULT 0 NOT NULL
);

--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying(255) NOT NULL,
    name character varying(255),
    picture text,
    created_at timestamp without time zone DEFAULT now()
);

--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;

--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);

--
-- Name: assessment_group assessment_group_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_group
    ADD CONSTRAINT assessment_group_pkey PRIMARY KEY (group_title, section_code, academic_year, semester, subject_code);

--
-- Name: assessment_learning_outcome assessment_learning_outcome_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT assessment_learning_outcome_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code, learning_outcome_code);

--
-- Name: assessment assessment_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment
    ADD CONSTRAINT assessment_pkey PRIMARY KEY (title, section_code, academic_year, semester, subject_code);

--
-- Name: enrolls enrolls_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT enrolls_pkey PRIMARY KEY (student_id, section_code, academic_year, semester);

--
-- Name: faculty faculty_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.faculty
    ADD CONSTRAINT faculty_pkey PRIMARY KEY (faculty_id);

--
-- Name: learning_outcome learning_outcome_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.learning_outcome
    ADD CONSTRAINT learning_outcome_pkey PRIMARY KEY (subject_code, code, section_code, academic_year, semester);

--
-- Name: offering_schedule offering_schedule_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offering_schedule
    ADD CONSTRAINT offering_schedule_pkey PRIMARY KEY (academic_year, semester);

--
-- Name: section section_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT section_pkey PRIMARY KEY (section_code, subject_code, academic_year, semester);

--
-- Name: students students_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_email_key UNIQUE (email);

--
-- Name: students students_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_pkey PRIMARY KEY (student_id);

--
-- Name: takes takes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_pkey PRIMARY KEY (student_id, title, section_code, academic_year, semester, subject_code);

--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);

--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

--
-- Name: assessment after_add_assessment; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER after_add_assessment AFTER INSERT ON public.assessment FOR EACH ROW EXECUTE FUNCTION public.add_assessment();

--
-- Name: enrolls after_student_enrolls; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER after_student_enrolls AFTER INSERT ON public.enrolls FOR EACH ROW EXECUTE FUNCTION public.student_enrolls();

--
-- Name: enrolls before_unenroll_student; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER before_unenroll_student BEFORE DELETE ON public.enrolls FOR EACH ROW EXECUTE FUNCTION public.unenroll_student();

--
-- Name: assessment_learning_outcome assessment_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT assessment_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES public.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: enrolls enrolls_section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT enrolls_section_fkey FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: learning_outcome learning_outcome_fk; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.learning_outcome
    ADD CONSTRAINT learning_outcome_fk FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: assessment_learning_outcome learning_outcome_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_learning_outcome
    ADD CONSTRAINT learning_outcome_fkey FOREIGN KEY (learning_outcome_code, section_code, academic_year, semester, subject_code) REFERENCES public.learning_outcome(code, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: section offering_sched_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT offering_sched_fkey FOREIGN KEY (academic_year, semester) REFERENCES public.offering_schedule(academic_year, semester);

--
-- Name: assessment_group section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment_group
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, academic_year, semester, subject_code) REFERENCES public.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: enrolls section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, subject_code, academic_year, semester) REFERENCES public.section(section_code, subject_code, academic_year, semester) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: assessment section_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assessment
    ADD CONSTRAINT section_fkey FOREIGN KEY (section_code, academic_year, semester, subject_code) REFERENCES public.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: section section_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.section
    ADD CONSTRAINT section_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

--
-- Name: enrolls students_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.enrolls
    ADD CONSTRAINT students_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: takes takes_student_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;

--
-- Name: takes takes_title_section_code_academic_year_semester_subject_co_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.takes
    ADD CONSTRAINT takes_title_section_code_academic_year_semester_subject_co_fkey FOREIGN KEY (title, section_code, academic_year, semester, subject_code) REFERENCES public.assessment(title, section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

--

