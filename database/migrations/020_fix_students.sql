-- Run this once on an existing database, after 016. Back up the database first.
-- New databases created from schema.sql need nothing from it.
-- To undo it, run database/rollbacks/020_fix_students.sql.
--
-- Corrects the made-up students that break the rules of 018, and then turns these rules on if they
-- are not on yet. Everyone else stays the same. The old details are saved in removed_data.
--
-- * Spaces in an email are removed. If someone already has that email, a number is added before the @.
-- * An email that is still not complete becomes the student ID, with the domain of the school.
-- * An empty name becomes "Unknown", and a year level is moved to the nearest one from 1 to 9.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.enrolls_section_idx') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 016 is missing.';
    END IF;
    IF EXISTS (SELECT 1 FROM public.students WHERE btrim(student_id) = '') THEN
        RAISE EXCEPTION 'Nothing was changed. A student has no ID. Correct this one first.';
    END IF;
END;
$$;

LOCK TABLE public.students IN SHARE ROW EXCLUSIVE MODE;

DO $$
DECLARE
    complete constant text := '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$';
    student record;
    cleaned text;
    fixed text;
    number integer;
    total integer := 0;
BEGIN
    FOR student IN
        SELECT * FROM (
            -- Of students with the same email, the first one keeps it
            SELECT s.*, row_number() OVER (PARTITION BY lower(email) ORDER BY student_id) > 1 AS is_repeated FROM public.students s
        ) AS s
        WHERE is_repeated OR email !~ complete OR btrim(first_name) = '' OR btrim(last_name) = '' OR year_level NOT BETWEEN 1 AND 9
        ORDER BY student_id
    LOOP
        cleaned := regexp_replace(student.email, '[[:space:]]', '', 'g');
        IF cleaned !~ complete THEN
            cleaned := lower(regexp_replace(student.student_id, '[@[:space:]]', '', 'g')) || '@g.msuiit.edu.ph';
        END IF;
        fixed := cleaned;
        number := 2;
        WHILE EXISTS (SELECT 1 FROM public.students WHERE lower(email) = lower(fixed) AND student_id <> student.student_id) LOOP
            fixed := split_part(cleaned, '@', 1) || number || '@' || split_part(cleaned, '@', 2);
            number := number + 1;
        END LOOP;

        INSERT INTO public.removed_data (source, data) VALUES ('020 students', jsonb_build_object(
            'student_id', student.student_id, 'email', student.email, 'first_name', student.first_name,
            'last_name', student.last_name, 'year_level', student.year_level, 'fixed_email', fixed
        ));
        UPDATE public.students SET
            email = fixed,
            first_name = CASE WHEN btrim(first_name) = '' THEN 'Unknown' ELSE first_name END,
            last_name = CASE WHEN btrim(last_name) = '' THEN 'Unknown' ELSE last_name END,
            year_level = LEAST(GREATEST(year_level, 1), 9)
        WHERE student_id = student.student_id;
        total := total + 1;
    END LOOP;
    RAISE NOTICE '% students were corrected.', total;
END;
$$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.students'::regclass AND conname = 'students_names_check') THEN
        RETURN;
    END IF;
    -- The same rules as in 018
    ALTER TABLE public.students
        ADD CONSTRAINT students_names_check CHECK (btrim(student_id) <> '' AND btrim(first_name) <> '' AND btrim(last_name) <> ''),
        ADD CONSTRAINT students_email_check CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
        ADD CONSTRAINT students_year_level_check CHECK (year_level BETWEEN 1 AND 9);
    CREATE UNIQUE INDEX students_lower_email_key ON public.students (lower(email));
    DROP INDEX public.students_lower_email_idx;
    ALTER TABLE public.students DROP CONSTRAINT students_email_key;
    INSERT INTO public.removed_data (source, data) VALUES ('020 turned on the rules of 018', '{}');
END;
$$;

COMMIT;
