-- Shows which migrations were run and counts the data. Changes nothing.
-- Run it before and after a restore or a migration, and compare the results.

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
