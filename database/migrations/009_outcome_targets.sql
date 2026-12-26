-- Run this once on an existing database, after 008. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/009_outcome_targets.sql.
--
-- Every class starts with the target of 60% that the app already used. Scores, grades and
-- the target of program outcomes are not changed.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.deleted_outcome_code') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 008 is missing.';
    END IF;
END;
$$;

-- The percentage a student needs to reach a learning outcome of this class
ALTER TABLE public.section ADD COLUMN outcome_target smallint DEFAULT 60 NOT NULL
    CONSTRAINT section_outcome_target_check CHECK (outcome_target BETWEEN 1 AND 100);

-- A target only for this learning outcome. NULL uses the one of the class
ALTER TABLE public.learning_outcome ADD COLUMN target smallint
    CONSTRAINT learning_outcome_target_check CHECK (target BETWEEN 1 AND 100);

COMMIT;
