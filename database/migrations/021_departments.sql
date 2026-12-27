-- Run this once on an existing database, after 020. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/021_departments.sql.
--
-- 021 to 028 belong together: they give every record one permanent ID. The app needs all of them.
-- Each one moves old tables to the schema "replaced" and copies them into new tables. 028 compares
-- both, and only then removes the old ones.
--
-- This one adds colleges and departments. The department that was typed for a teacher becomes a real
-- one. Its college is not known, so an admin chooses it later.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = to_regclass('public.students') AND conname = 'students_names_check') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 018 or 020 is missing.';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'takes_enrolls_fkey') OR NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'section_names_check') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 017 or 019 is missing.';
    END IF;
END;
$$;

CREATE SCHEMA replaced;

CREATE FUNCTION public.set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

CREATE TABLE public.colleges (
    id integer GENERATED ALWAYS AS IDENTITY,
    code character varying(10) NOT NULL,
    name character varying(128) NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT colleges_pkey PRIMARY KEY (id),
    CONSTRAINT colleges_code_key UNIQUE (code),
    CONSTRAINT colleges_code_check CHECK (code = upper(btrim(code)) AND code <> ''),
    CONSTRAINT colleges_name_check CHECK (btrim(name) <> '')
);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.colleges FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.departments (
    id integer GENERATED ALWAYS AS IDENTITY,
    college_id integer,  -- empty until an admin chooses it
    name character varying(128) NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT departments_pkey PRIMARY KEY (id),
    CONSTRAINT departments_name_check CHECK (btrim(name) <> ''),
    CONSTRAINT departments_college_fkey FOREIGN KEY (college_id) REFERENCES public.colleges(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX departments_name_key ON public.departments (lower(name));
CREATE INDEX departments_college_idx ON public.departments (college_id);
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.departments FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.departments (name)
SELECT min(btrim(department)) FROM public.users WHERE btrim(department) <> '' GROUP BY lower(btrim(department)) ORDER BY 1;

ALTER TABLE public.users ADD COLUMN department_id integer;
ALTER TABLE public.users ADD CONSTRAINT users_department_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE RESTRICT;
UPDATE public.users u SET department_id = d.id FROM public.departments d WHERE lower(d.name) = lower(btrim(u.department));
ALTER TABLE public.users DROP COLUMN department;
CREATE INDEX users_department_idx ON public.users (department_id);

-- Like every other table: an identity column, and times with a time zone
ALTER TABLE public.users ALTER COLUMN created_at TYPE timestamp with time zone;
ALTER TABLE public.users ADD COLUMN updated_at timestamp with time zone;
ALTER TABLE public.users ALTER COLUMN updated_at SET DEFAULT now();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.users FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
ALTER TABLE public.users ALTER COLUMN id DROP DEFAULT;
DROP SEQUENCE public.users_id_seq;
ALTER TABLE public.users ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY;
SELECT setval('public.users_id_seq', COALESCE(max(id), 1), count(*) > 0) FROM public.users;

COMMIT;
