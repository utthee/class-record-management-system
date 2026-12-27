-- Undoes migration 027. Undo 028 first.

BEGIN;

DROP INDEX public.login_sessions_user_idx;
ALTER TABLE public.login_sessions RENAME TO login_session;
ALTER TABLE public.login_session RENAME CONSTRAINT login_sessions_pkey TO login_session_pkey;
ALTER TABLE public.login_session RENAME CONSTRAINT login_sessions_user_fkey TO login_session_user_id_fkey;

ALTER TABLE public.school_settings RENAME TO school_setting;
ALTER TABLE public.school_setting RENAME CONSTRAINT school_settings_pkey TO school_setting_pkey;
ALTER TABLE public.school_setting RENAME CONSTRAINT school_settings_one_row_check TO school_setting_one_row_check;
ALTER TABLE public.school_setting RENAME CONSTRAINT school_settings_grading_scale_check TO school_setting_grading_scale_check;

COMMIT;
