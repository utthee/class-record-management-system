-- Run this once on an existing database, after 021. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/022_programs_and_outcomes.sql.
--
-- Programs get an ID. Codes that students use without a program become programs without a name, which
-- the app shows as "Needs setup". One table has the outcomes of programs and of general education (GE).

BEGIN;

DO $$
BEGIN
    IF to_regnamespace('replaced') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 021 is missing.';
    END IF;
END;
$$;

CREATE TABLE public.programs (
    id integer GENERATED ALWAYS AS IDENTITY,
    code character varying(10) NOT NULL,
    name character varying(128),  -- empty until an admin sets it up
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT programs_pkey PRIMARY KEY (id),
    CONSTRAINT programs_code_key UNIQUE (code),
    CONSTRAINT programs_code_check CHECK (code = upper(btrim(code)) AND code <> ''),
    CONSTRAINT programs_name_check CHECK (btrim(name) <> '')
);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.programs FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.programs (code, name, created_at, updated_at)
SELECT code, p.name, NULL, NULL FROM public.program p
FULL JOIN (SELECT DISTINCT upper(btrim(program_code)) AS code FROM public.students WHERE btrim(program_code) <> '') s USING (code)
ORDER BY code;

CREATE TABLE public.outcomes (
    id integer GENERATED ALWAYS AS IDENTITY,
    program_id integer,  -- the program of a program outcome (PO). Empty for an outcome of general education (GE)
    code character varying(10) NOT NULL,
    description character varying(500) NOT NULL,
    display_order integer NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT outcomes_pkey PRIMARY KEY (id),
    CONSTRAINT outcomes_text_check CHECK (btrim(code) <> '' AND btrim(description) <> ''),
    CONSTRAINT outcomes_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX outcomes_code_key ON public.outcomes (program_id, upper(code)) NULLS NOT DISTINCT;
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.outcomes FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.outcomes (id, program_id, code, description, display_order, is_active, created_at, updated_at)
OVERRIDING SYSTEM VALUE
SELECT o.id, p.id, o.code, o.description, o.display_order, o.is_active, NULL, NULL
FROM public.program_outcome o JOIN public.programs p ON p.code = o.program_code;
SELECT setval('public.outcomes_id_seq', COALESCE(max(id), 1), count(*) > 0) FROM public.outcomes;

-- Codes of deleted outcomes are not used again
CREATE TABLE public.deleted_outcome_codes (
    program_id integer,  -- empty for general education
    code character varying(10) NOT NULL,
    CONSTRAINT deleted_outcome_codes_key UNIQUE NULLS NOT DISTINCT (program_id, code),
    CONSTRAINT deleted_outcome_codes_program_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE CASCADE
);
INSERT INTO public.deleted_outcome_codes (program_id, code)
SELECT p.id, d.code FROM public.deleted_outcome_code d JOIN public.programs p ON p.code = d.program_code;

ALTER TABLE public.program SET SCHEMA replaced;
ALTER TABLE public.program_outcome SET SCHEMA replaced;
ALTER TABLE public.deleted_outcome_code SET SCHEMA replaced;

COMMIT;
