-- Undoes migration 030. Go back to the older code too.
--
-- Every assessment from before 030 gets its old weight back. One that was added later gets the share of the
-- grade that it has now. The older code has no categories and counts every assessment, so what teachers changed
-- since 030 is only kept in rollback_030_categories and rollback_030_assessments.

BEGIN;

CREATE TABLE public.rollback_030_categories AS SELECT * FROM public.grade_categories;
CREATE TABLE public.rollback_030_assessments AS SELECT id, class_id, category_id, is_counted FROM public.assessments;

ALTER TABLE public.assessments ADD COLUMN weight numeric;
-- updated_at says when a teacher changed something, so it stays as it is
ALTER TABLE public.assessments DISABLE TRIGGER set_updated_at;
UPDATE public.assessments a SET weight = (r.data->>'weight')::numeric
    FROM public.removed_data r WHERE r.source = '030 weights' AND (r.data->>'assessment_id')::integer = a.id;
UPDATE public.assessments a SET weight = LEAST(share.weight, 1)
FROM (
    SELECT a.id, g.weight * CASE g.counting
        WHEN 'equal' THEN 1.0 / count(*) OVER (PARTITION BY g.id)
        ELSE a.max_score::numeric / sum(a.max_score) OVER (PARTITION BY g.id) END AS weight
    FROM public.assessments a JOIN public.grade_categories g ON g.id = a.category_id
) AS share WHERE share.id = a.id AND a.weight IS NULL;
ALTER TABLE public.assessments ENABLE TRIGGER set_updated_at;
DELETE FROM public.removed_data WHERE source = '030 weights';

ALTER TABLE public.assessments
    DROP COLUMN category_id,
    DROP COLUMN is_counted,
    ALTER COLUMN weight SET NOT NULL,
    DROP CONSTRAINT assessments_values_check;
ALTER TABLE public.assessments ADD CONSTRAINT assessments_values_check CHECK (max_score > 0 AND weight > 0 AND weight <= 1);
DROP TABLE public.grade_categories;

COMMIT;
