-- Run this once on an existing database, after 013. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/014_stored_percentages.sql.
--
-- enrolls.grade was a copy of the percentage. The app always computes it from the scores, and
-- nothing reads the copy. The old values are saved in removed_data.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.removed_data') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 013 is missing.';
    END IF;
END;
$$;

INSERT INTO public.removed_data (source, data)
SELECT 'enrolls.grade', to_jsonb(e) FROM public.enrolls e WHERE grade IS NOT NULL;

ALTER TABLE public.enrolls DROP COLUMN grade;

COMMIT;
