-- Run this once on an existing database, after 003. Back up the database first.
-- Follow docs/moving-to-the-real-database.md, which rehearses it on a copy.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/004_missing_scores.sql.
--
-- No score is changed. Every existing 0 stays 0 and is marked for review.

BEGIN;

-- Stop with a clear message if old data breaks the new rules.
DO $$
DECLARE
    bad_scores integer;
    bad_assessments integer;
BEGIN
    SELECT count(*) INTO bad_scores FROM public.takes
    WHERE NOT (score >= 0 AND score < 'Infinity');

    SELECT count(*) INTO bad_assessments FROM public.assessment
    WHERE NOT (max_score > 0 AND weight > 0 AND weight <= 1 AND benchmark > 0 AND benchmark <= 1);

    IF bad_scores + bad_assessments > 0 THEN
        RAISE EXCEPTION 'Nothing was changed. Fix these first: % negative or invalid scores, % assessments with an invalid highest score, weight or benchmark.',
            bad_scores, bad_assessments;
    END IF;
END;
$$;

-- An empty score means "not scored yet". New cells start empty.
ALTER TABLE public.takes ALTER COLUMN score DROP NOT NULL;
ALTER TABLE public.takes ALTER COLUMN score DROP DEFAULT;

-- A student without any scores has no percentage.
ALTER TABLE public.enrolls ALTER COLUMN grade DROP NOT NULL;

-- Old zeros may be missing scores. Only a teacher can tell.
ALTER TABLE public.takes ADD COLUMN needs_review boolean DEFAULT false NOT NULL;
UPDATE public.takes SET needs_review = true WHERE score = 0;

ALTER TABLE public.takes ADD CONSTRAINT takes_score_check
    CHECK (score >= 0 AND score < 'Infinity');
ALTER TABLE public.takes ADD CONSTRAINT takes_needs_review_check
    CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0));
ALTER TABLE public.assessment ADD CONSTRAINT assessment_values_check
    CHECK (max_score > 0 AND weight > 0 AND weight <= 1 AND benchmark > 0 AND benchmark <= 1);

COMMIT;
