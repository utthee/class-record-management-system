-- Run this once on an existing database, after 011. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/012_grading_scales.sql.
--
-- Every class gets its own grading scale. Existing classes, and the school default, start with
-- the scale that the app already used, so no grade changes.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'students' AND column_name = 'needs_review') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 011 is missing.';
    END IF;
END;
$$;

-- A scale is the lowest percentage of each grade: 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75 and 3.00.
-- Each one is lower than the one before it. 5.00 always starts at 0, so there can be no gap or overlap.
CREATE FUNCTION public.is_grading_scale(scale numeric[]) RETURNS boolean
    LANGUAGE sql IMMUTABLE
    AS $$
    SELECT COALESCE(
        array_ndims(scale) = 1 AND array_lower(scale, 1) = 1 AND array_length(scale, 1) = 9
        AND scale[1] <= 100 AND scale[1] > scale[2] AND scale[2] > scale[3] AND scale[3] > scale[4] AND scale[4] > scale[5]
        AND scale[5] > scale[6] AND scale[6] > scale[7] AND scale[7] > scale[8] AND scale[8] > scale[9] AND scale[9] > 0,
        false
    );
$$;

ALTER TABLE public.section
    ADD COLUMN grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL
        CONSTRAINT section_grading_scale_check CHECK (public.is_grading_scale(grading_scale)),
    -- True if the teacher chose the scale. A class can also have an earlier school default
    ADD COLUMN has_custom_scale boolean DEFAULT false NOT NULL;

-- Settings of the whole school. There is always exactly one row
CREATE TABLE public.school_setting (
    id boolean DEFAULT true NOT NULL,
    grading_scale numeric(5,2)[] DEFAULT '{98,92,86,80,74,68,62,56,50}' NOT NULL,
    can_customize_scale boolean DEFAULT true NOT NULL,
    CONSTRAINT school_setting_pkey PRIMARY KEY (id),
    CONSTRAINT school_setting_one_row_check CHECK (id),
    CONSTRAINT school_setting_grading_scale_check CHECK (public.is_grading_scale(grading_scale))
);
INSERT INTO public.school_setting DEFAULT VALUES;

COMMIT;
