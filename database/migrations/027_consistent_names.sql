-- Run this once on an existing database, after 026. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/027_consistent_names.sql.
--
-- The last two tables get a name in the plural, like all others.

BEGIN;

DO $$
BEGIN
    IF to_regclass('public.scores') IS NULL THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 026 is missing.';
    END IF;
END;
$$;

ALTER TABLE public.login_session RENAME TO login_sessions;
ALTER TABLE public.login_sessions RENAME CONSTRAINT login_session_pkey TO login_sessions_pkey;
ALTER TABLE public.login_sessions RENAME CONSTRAINT login_session_user_id_fkey TO login_sessions_user_fkey;
CREATE INDEX login_sessions_user_idx ON public.login_sessions (user_id);

ALTER TABLE public.school_setting RENAME TO school_settings;
ALTER TABLE public.school_settings RENAME CONSTRAINT school_setting_pkey TO school_settings_pkey;
ALTER TABLE public.school_settings RENAME CONSTRAINT school_setting_one_row_check TO school_settings_one_row_check;
ALTER TABLE public.school_settings RENAME CONSTRAINT school_setting_grading_scale_check TO school_settings_grading_scale_check;

COMMIT;
