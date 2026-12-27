-- Undoes migration 013 and brings the saved rows back. Undo the later migrations first.
--
-- Groups of a class that was removed in the meantime have no place anymore. They are left out.

BEGIN;

CREATE TABLE public.faculty (
    faculty_id character varying(10) NOT NULL,
    first_name character varying(50) NOT NULL,
    last_name character varying(50) NOT NULL,
    CONSTRAINT faculty_pkey PRIMARY KEY (faculty_id)
);
INSERT INTO public.faculty
SELECT f.* FROM public.removed_data, jsonb_populate_record(NULL::public.faculty, data) f WHERE source = 'faculty';

CREATE TABLE public.assessment_group (
    group_title character varying(20) NOT NULL,
    section_code character varying(10) NOT NULL,
    academic_year character varying(9) NOT NULL,
    semester integer NOT NULL,
    subject_code character varying(10) NOT NULL,
    weight real NOT NULL,
    CONSTRAINT assessment_group_pkey PRIMARY KEY (group_title, section_code, academic_year, semester, subject_code)
);
INSERT INTO public.assessment_group
SELECT g.* FROM public.removed_data, jsonb_populate_record(NULL::public.assessment_group, data) g
WHERE source = 'assessment_group' AND EXISTS (
    SELECT 1 FROM public.section s
    WHERE (s.section_code, s.subject_code, s.academic_year, s.semester) = (g.section_code, g.subject_code, g.academic_year, g.semester)
);
ALTER TABLE public.assessment_group ADD CONSTRAINT section_fkey
    FOREIGN KEY (section_code, academic_year, semester, subject_code)
    REFERENCES public.section(section_code, academic_year, semester, subject_code) ON UPDATE CASCADE ON DELETE CASCADE;

DROP TABLE public.removed_data;

COMMIT;
