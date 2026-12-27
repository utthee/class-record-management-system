-- Run this once on an existing database, after 014. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/015_exact_decimals.sql.
--
-- Scores and weights were stored as "real", which keeps about 7 digits and can't store 0.3 exactly.
-- They become exact decimals with the value that the app already showed and computed with, so no
-- grade changes. Highest scores are whole numbers, which are exact already.

BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'enrolls' AND column_name = 'grade') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 014 is missing.';
    END IF;
END;
$$;

-- Write a real as the shortest number that is the same real, like the app reads it: 0.3 and not 0.300000012
SET LOCAL extra_float_digits = 1;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.takes WHERE score::text::numeric::real <> score)
        OR EXISTS (SELECT 1 FROM public.assessment WHERE weight::text::numeric::real <> weight) THEN
        RAISE EXCEPTION 'Nothing was changed. A score or weight would get another value.';
    END IF;
END;
$$;

-- The rules are made again, so they compare exact decimals too
ALTER TABLE public.takes DROP CONSTRAINT takes_score_check, DROP CONSTRAINT takes_needs_review_check;
ALTER TABLE public.takes ALTER COLUMN score TYPE numeric USING score::text::numeric;
ALTER TABLE public.takes
    ADD CONSTRAINT takes_score_check CHECK (score >= 0 AND score < 'Infinity'),
    ADD CONSTRAINT takes_needs_review_check CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0));

ALTER TABLE public.assessment DROP CONSTRAINT assessment_values_check;
ALTER TABLE public.assessment ALTER COLUMN weight TYPE numeric USING weight::text::numeric;
ALTER TABLE public.assessment ADD CONSTRAINT assessment_values_check CHECK (max_score > 0 AND weight > 0 AND weight <= 1);

COMMIT;
