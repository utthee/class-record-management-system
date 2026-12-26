-- Run this once on an existing database, after 006. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/007_program_outcomes.sql.
--
-- Only adds empty tables. No program or outcome is invented, and nothing about
-- classes, learning outcomes, scores or grades is changed. The app marks programs
-- without outcomes and classes without learning outcomes as "Needs setup".

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.dismissed_email_notice') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 006 is missing.';
    END IF;
END;
$$;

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

COMMIT;
