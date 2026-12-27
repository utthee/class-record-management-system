-- Undoes migration 021. Undo 022 to 028 first, and go back to the older code too.
-- Colleges, and departments without a teacher, are kept in rollback_021_colleges and
-- rollback_021_departments, because the older tables have no place for them.

BEGIN;

DROP TRIGGER set_updated_at ON public.users;
ALTER TABLE public.users ALTER COLUMN id DROP IDENTITY;
CREATE SEQUENCE public.users_id_seq AS integer OWNED BY public.users.id;
SELECT setval('public.users_id_seq', COALESCE(max(id), 1), count(*) > 0) FROM public.users;
ALTER TABLE public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);
ALTER TABLE public.users DROP COLUMN updated_at;
ALTER TABLE public.users ALTER COLUMN created_at TYPE timestamp without time zone;

ALTER TABLE public.users ADD COLUMN department character varying(100);
UPDATE public.users u SET department = left(d.name, 100) FROM public.departments d WHERE d.id = u.department_id;
ALTER TABLE public.users DROP COLUMN department_id;

CREATE TABLE public.rollback_021_departments AS TABLE public.departments;
CREATE TABLE public.rollback_021_colleges AS TABLE public.colleges;
DROP TABLE public.departments;
DROP TABLE public.colleges;
DROP FUNCTION public.set_updated_at();
DROP SCHEMA replaced;

COMMIT;
