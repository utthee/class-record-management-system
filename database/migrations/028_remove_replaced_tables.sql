-- Run this once on an existing database, after 027. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/028_remove_replaced_tables.sql.
--
-- Compares every row of the old tables with the new ones. If one is missing, different or extra, this
-- stops and changes nothing. Only then the old tables are removed.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.school_settings') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 027 is missing.';
    END IF;
END;
$$;

CREATE TEMPORARY VIEW class_keys AS
SELECT cl.id AS class_id, cl.section_code, upper(c.code) AS subject_code, t.academic_year, t.semester, cl.teacher_id,
       COALESCE(cl.custom_name, c.name) AS name, cl.outcome_target, cl.grading_scale, cl.has_custom_scale, cl.deleted_at
FROM public.classes cl JOIN public.courses c ON c.id = cl.course_id JOIN public.terms t ON t.id = cl.term_id;

CREATE TEMPORARY VIEW comparison AS
SELECT 'students' AS part,
    ARRAY(SELECT ROW(student_id, first_name, last_name, year_level, upper(btrim(program_code)), email, email_changed_at, needs_review, added_by, added_at)::text
        FROM replaced.students ORDER BY 1) AS old,
    ARRAY(SELECT ROW(student_number, first_name, last_name, year_level, COALESCE(p.code, CASE WHEN o.program_code IS NOT NULL THEN '' END), email, email_changed_at, needs_review, created_by, s.created_at)::text
        FROM public.students s LEFT JOIN public.programs p ON p.id = s.program_id
        LEFT JOIN (SELECT student_id, program_code FROM replaced.students WHERE btrim(program_code) = '') o ON o.student_id = s.student_number ORDER BY 1) AS new
UNION ALL SELECT 'terms',
    ARRAY(SELECT ROW(academic_year, semester)::text FROM replaced.offering_schedule ORDER BY 1),
    ARRAY(SELECT ROW(academic_year, semester)::text FROM public.terms ORDER BY 1)
UNION ALL SELECT 'classes',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, user_id, btrim(subject_name), outcome_target, grading_scale, has_custom_scale, deleted_at)::text
        FROM replaced.section ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, teacher_id, name, outcome_target, grading_scale, has_custom_scale, deleted_at)::text
        FROM class_keys ORDER BY 1)
UNION ALL SELECT 'learning outcomes',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, code, description, target)::text FROM replaced.learning_outcome ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, number, description, target)::text
        FROM public.learning_outcomes JOIN class_keys USING (class_id) ORDER BY 1)
UNION ALL SELECT 'links of learning outcomes',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, learning_outcome_code, program_outcome_id)::text FROM replaced.learning_outcome_link ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, number, outcome_id)::text
        FROM public.learning_outcome_links l JOIN public.learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN class_keys USING (class_id) ORDER BY 1)
UNION ALL SELECT 'outcomes',
    ARRAY(SELECT ROW(id, program_code, code, description, display_order, is_active)::text FROM replaced.program_outcome ORDER BY 1),
    ARRAY(SELECT ROW(o.id, p.code, o.code, description, display_order, is_active)::text
        FROM public.outcomes o LEFT JOIN public.programs p ON p.id = o.program_id ORDER BY 1)
UNION ALL SELECT 'enrollments',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, student_id)::text FROM replaced.enrolls ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, student_number)::text
        FROM public.enrollments e JOIN class_keys USING (class_id) JOIN public.students s ON s.id = e.student_id ORDER BY 1)
UNION ALL SELECT 'assessments',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, title, max_score, date_taken, description, type, weight)::text FROM replaced.assessment ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, title, max_score, date_given, description, type, weight)::text
        FROM public.assessments JOIN class_keys USING (class_id) ORDER BY 1)
UNION ALL SELECT 'learning outcomes of assessments',
    ARRAY(SELECT ROW(section_code, upper(btrim(subject_code)), academic_year, semester, title, learning_outcome_code)::text FROM replaced.assessment_learning_outcome ORDER BY 1),
    ARRAY(SELECT ROW(section_code, subject_code, academic_year, semester, title, number)::text
        FROM public.assessment_learning_outcomes l JOIN public.assessments a ON a.id = l.assessment_id
        JOIN public.learning_outcomes lo ON lo.id = l.learning_outcome_id JOIN class_keys k ON k.class_id = l.class_id ORDER BY 1);

DO $$
DECLARE
    different text;
    old_count bigint;
    new_count bigint;
    same_count bigint;
BEGIN
    SELECT string_agg(part, ', ') INTO different FROM comparison WHERE old <> new;

    -- Scores are compared one by one, because there can be millions
    SELECT count(*) INTO old_count FROM replaced.takes;
    SELECT count(*) INTO new_count FROM public.scores;
    SELECT count(*) INTO same_count
    FROM replaced.takes t
    JOIN class_keys k ON (k.section_code, k.subject_code, k.academic_year, k.semester) = (t.section_code, upper(btrim(t.subject_code)), t.academic_year, t.semester)
    JOIN public.students s ON s.student_number = t.student_id
    JOIN public.enrollments e ON e.class_id = k.class_id AND e.student_id = s.id
    JOIN public.assessments a ON a.class_id = k.class_id AND a.title = t.title
    JOIN public.scores sc ON sc.enrollment_id = e.id AND sc.assessment_id = a.id
    WHERE sc.score IS NOT DISTINCT FROM t.score AND sc.needs_review = t.needs_review;
    IF old_count <> new_count OR old_count <> same_count THEN
        different := concat_ws(', ', different, 'scores');
    END IF;

    IF different IS NOT NULL THEN
        RAISE EXCEPTION 'Nothing was changed. The new tables are not the same as the old ones: %.', different;
    END IF;
END;
$$;

DROP VIEW comparison;
DROP VIEW class_keys;
DROP SCHEMA replaced CASCADE;

COMMIT;
