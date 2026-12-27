-- Undoes migration 024. Undo the later ones first. What an admin added since is kept in tables that
-- start with rollback_024, because the older tables have no place for it.

BEGIN;

CREATE TABLE public.rollback_024_courses AS TABLE public.courses;
CREATE TABLE public.rollback_024_program_courses AS TABLE public.program_courses;
CREATE TABLE public.rollback_024_course_learning_outcomes AS TABLE public.course_learning_outcomes;
CREATE TABLE public.rollback_024_course_learning_outcome_links AS TABLE public.course_learning_outcome_links;
DROP TABLE public.course_learning_outcome_links;
DROP TABLE public.course_learning_outcomes;
DROP TABLE public.program_courses;
DROP TABLE public.courses;
DROP TABLE public.terms;
ALTER TABLE replaced.offering_schedule SET SCHEMA public;

COMMIT;
