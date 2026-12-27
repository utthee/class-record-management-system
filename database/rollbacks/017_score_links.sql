-- Undoes migration 017.

BEGIN;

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
CREATE TRIGGER before_unenroll_student BEFORE DELETE ON public.enrolls FOR EACH ROW EXECUTE FUNCTION public.unenroll_student();

ALTER TABLE public.takes ADD CONSTRAINT takes_student_id_fkey
    FOREIGN KEY (student_id) REFERENCES public.students(student_id) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE public.takes DROP CONSTRAINT takes_enrolls_fkey;
ALTER TABLE public.takes ALTER COLUMN academic_year TYPE character varying(20);

COMMIT;
