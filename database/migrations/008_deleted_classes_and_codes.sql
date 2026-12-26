-- Run this once on an existing database, after 007. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/008_deleted_classes_and_codes.sql.
--
-- Classes, students, scores and grades are not changed. Every class starts as not deleted.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.learning_outcome_link') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 007 is missing.';
    END IF;
END;
$$;

-- When a teacher deleted the class, or NULL. Nothing in the class is removed, so it can be restored.
ALTER TABLE public.section ADD COLUMN deleted_at timestamp with time zone;

-- Codes of deleted program outcomes, in capitals. They are never used again in the same program.
CREATE TABLE public.deleted_outcome_code (
    program_code character varying(10) NOT NULL,
    code character varying(10) NOT NULL,
    CONSTRAINT deleted_outcome_code_pkey PRIMARY KEY (program_code, code),
    CONSTRAINT deleted_outcome_code_program_fkey FOREIGN KEY (program_code) REFERENCES public.program(code) ON DELETE CASCADE
);

-- Outcomes that were deleted before this migration are in the change log as "BSCS PO2".
-- A code that is in use again stays in use.
INSERT INTO public.deleted_outcome_code (program_code, code)
SELECT DISTINCT p.code, upper(substr(l.target, length(p.code) + 2))
FROM public.program p
JOIN public.change_log l ON l.action = 'delete_outcome' AND starts_with(l.target, p.code || ' ')
WHERE length(l.target) - length(p.code) - 1 BETWEEN 1 AND 10
  AND l.id > COALESCE((SELECT max(id) FROM public.change_log WHERE action = 'add_program' AND target = p.code), 0)
  AND NOT EXISTS (
      SELECT 1 FROM public.program_outcome o
      WHERE o.program_code = p.code AND upper(o.code) = upper(substr(l.target, length(p.code) + 2))
  );

COMMIT;
