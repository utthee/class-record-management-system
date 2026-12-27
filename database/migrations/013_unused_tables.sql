-- Run this once on an existing database, after 012. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/013_unused_tables.sql.
--
-- Nothing in the app uses faculty and assessment_group. Their rows are saved in removed_data first.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.school_setting') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 012 is missing.';
    END IF;
END;
$$;

-- What migrations removed, so a rollback can bring it back. The app does not use it
CREATE TABLE public.removed_data (
    source character varying(50) NOT NULL,  -- the table it comes from
    data jsonb NOT NULL,
    removed_at timestamp with time zone DEFAULT now() NOT NULL
);
INSERT INTO public.removed_data (source, data) SELECT 'faculty', to_jsonb(f) FROM public.faculty f;
INSERT INTO public.removed_data (source, data) SELECT 'assessment_group', to_jsonb(g) FROM public.assessment_group g;

DROP TABLE public.faculty;
DROP TABLE public.assessment_group;

COMMIT;
