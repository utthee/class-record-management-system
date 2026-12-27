-- Lists saved data that breaks a rule of migrations 017 to 019. Changes nothing, and works before
-- and after them. It reads the tables from before 021, so it is not needed on a newer database. No rows means that everything is fine.

SELECT * FROM (
    SELECT '017' AS migration, 'A score of a student who is not in the class' AS problem,
           concat_ws(', ', student_id, title, subject_code, section_code, academic_year, 'term ' || semester) AS found
    FROM public.takes t WHERE NOT EXISTS (
        SELECT 1 FROM public.enrolls e WHERE (e.student_id, e.section_code, e.subject_code, e.academic_year, e.semester)
            = (t.student_id, t.section_code, t.subject_code, t.academic_year, t.semester)
    )
    UNION ALL
    SELECT '018', 'A student without an ID or name', concat_ws(', ', student_id, first_name, last_name)
    FROM public.students WHERE btrim(student_id) = '' OR btrim(first_name) = '' OR btrim(last_name) = ''
    UNION ALL
    SELECT '018', 'An email address that is not complete', concat_ws(', ', student_id, email)
    FROM public.students WHERE email !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'
    UNION ALL
    SELECT '018', 'A year level that is not from 1 to 9', concat_ws(', ', student_id, 'year ' || year_level)
    FROM public.students WHERE year_level NOT BETWEEN 1 AND 9
    UNION ALL
    SELECT '018', 'The same email address for several students', lower(email) || ': ' || string_agg(student_id, ', ' ORDER BY student_id)
    FROM public.students GROUP BY lower(email) HAVING count(*) > 1
    UNION ALL
    SELECT '019', 'A term that is not possible', concat_ws(', ', academic_year, 'term ' || semester)
    FROM public.offering_schedule WHERE semester NOT BETWEEN 1 AND 3
        OR CASE WHEN academic_year ~ '^[0-9]{4}-[0-9]{4}$' THEN right(academic_year, 4)::integer <> left(academic_year, 4)::integer + 1 ELSE true END
    UNION ALL
    SELECT '019', 'A class without a section, subject code or subject name', concat_ws(', ', subject_code, section_code, academic_year, 'term ' || semester)
    FROM public.section WHERE btrim(section_code) = '' OR btrim(subject_code) = '' OR btrim(subject_name) = ''
    UNION ALL
    SELECT '019', 'A learning outcome without a description', concat_ws(', ', 'LO' || code, subject_code, section_code, academic_year, 'term ' || semester)
    FROM public.learning_outcome WHERE code < 1 OR btrim(description) = ''
    UNION ALL
    SELECT '019', 'An assessment without a title or type', concat_ws(', ', title, subject_code, section_code, academic_year, 'term ' || semester)
    FROM public.assessment WHERE btrim(title) = '' OR btrim(type) = ''
    UNION ALL
    SELECT '019', 'A program without a name', code FROM public.program WHERE btrim(name) = ''
) AS problems ORDER BY 1, 2, 3;
