-- Shows which migrations were run and counts the data. Changes nothing.
-- Run it before and after a restore or a migration, and compare the results.

-- 021 to 028 move everything into new tables, so what is counted depends on them
SELECT to_regclass('public.departments') IS NOT NULL AS has_021,
       to_regclass('public.scores') IS NOT NULL AND to_regnamespace('replaced') IS NULL AS has_new_tables \gset

\if :has_021

SELECT
    true AS "001 to 020 done",
    true AS "021 done",
    to_regclass('public.outcomes') IS NOT NULL AS "022 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'students' AND column_name = 'student_number') AS "023 done",
    to_regclass('public.courses') IS NOT NULL AS "024 done",
    to_regclass('public.classes') IS NOT NULL AS "025 done",
    to_regclass('public.scores') IS NOT NULL AS "026 done",
    to_regclass('public.login_sessions') IS NOT NULL AS "027 done",
    to_regclass('public.scores') IS NOT NULL AND to_regnamespace('replaced') IS NULL AS "028 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'programs' AND column_name = 'source') AS "029 done",
    to_regclass('public.grade_categories') IS NOT NULL AS "030 done",
    to_regclass('public.attendance_sessions') IS NOT NULL AS "031 done",
    EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'enrollments' AND column_name = 'joined_on') AS "032 done";

\else

SELECT
    (SELECT count(*) = 5 FROM information_schema.key_column_usage
        WHERE table_schema = 'public' AND constraint_name = 'enrolls_pkey') AS "001 done",
    to_regclass('public.login_session') IS NOT NULL AS "002 done",
    -- 005 moves the table of 003 into change_log
    COALESCE(to_regclass('public.student_change_log'), to_regclass('public.change_log')) IS NOT NULL AS "003 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'takes' AND column_name = 'needs_review') AS "004 done",
    to_regclass('public.change_log') IS NOT NULL AS "005 done",
    to_regclass('public.dismissed_email_notice') IS NOT NULL AS "006 done",
    to_regclass('public.program_outcome') IS NOT NULL AS "007 done",
    to_regclass('public.deleted_outcome_code') IS NOT NULL AS "008 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'section' AND column_name = 'outcome_target') AS "009 done",
    to_regclass('public.removed_benchmark') IS NOT NULL AS "010 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'students' AND column_name = 'needs_review') AS "011 done",
    to_regclass('public.school_setting') IS NOT NULL AS "012 done",
    to_regclass('public.removed_data') IS NOT NULL AS "013 done",
    NOT EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'enrolls' AND column_name = 'grade') AS "014 done",
    EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'takes' AND column_name = 'score' AND data_type = 'numeric') AS "015 done",
    to_regclass('public.enrolls_section_idx') IS NOT NULL AS "016 done",
    EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'takes_enrolls_fkey') AS "017 done",
    EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'students_names_check') AS "018 done",
    EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'section_names_check') AS "019 done",
    -- 020 only corrects students, and turns on the rules of 018
    EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'students_names_check') AS "020 done";

\endif

\if :has_new_tables

SELECT
    (SELECT count(*) FROM public.users) AS users,
    (SELECT count(*) FROM public.classes) AS classes,
    (SELECT count(*) FROM public.students) AS students,
    (SELECT count(*) FROM public.enrollments) AS enrolled,
    (SELECT count(*) FROM public.assessments) AS assessments,
    (SELECT count(*) FROM public.scores) AS scores;

SELECT
    round(sum(score)::numeric, 2) AS "total of all scores",
    count(*) FILTER (WHERE score = 0) AS zeros,
    count(*) FILTER (WHERE score IS NULL) AS missing
FROM public.scores;

\elif :has_021

\echo 'The updates 021 to 028 belong together. Run the ones that are missing, then this file again to count the data.'

\else

SELECT
    (SELECT count(*) FROM public.users) AS users,
    (SELECT count(*) FROM public.section) AS classes,
    (SELECT count(*) FROM public.students) AS students,
    (SELECT count(*) FROM public.enrolls) AS enrolled,
    (SELECT count(*) FROM public.assessment) AS assessments,
    (SELECT count(*) FROM public.takes) AS scores;

SELECT
    round(sum(score)::numeric, 2) AS "total of all scores",
    count(*) FILTER (WHERE score = 0) AS zeros,
    count(*) FILTER (WHERE score IS NULL) AS missing
FROM public.takes;

\endif
