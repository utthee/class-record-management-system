-- Undoes migration 015. Scores that were saved with more than about 7 digits are rounded, as before.

BEGIN;

ALTER TABLE public.takes DROP CONSTRAINT takes_score_check, DROP CONSTRAINT takes_needs_review_check;
ALTER TABLE public.takes ALTER COLUMN score TYPE real;
ALTER TABLE public.takes
    ADD CONSTRAINT takes_score_check CHECK (score >= 0 AND score < 'Infinity'),
    ADD CONSTRAINT takes_needs_review_check CHECK (NOT needs_review OR (score IS NOT NULL AND score = 0));

ALTER TABLE public.assessment DROP CONSTRAINT assessment_values_check;
ALTER TABLE public.assessment ALTER COLUMN weight TYPE real;
ALTER TABLE public.assessment ADD CONSTRAINT assessment_values_check CHECK (max_score > 0 AND weight > 0 AND weight <= 1);

COMMIT;
