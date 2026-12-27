-- Run this once on an existing database, after 029. Back up the database first.
-- New databases created from schema.sql already include this change.
-- To undo it, run database/rollbacks/030_grade_categories.sql.
--
-- A class now has weighted categories, and an assessment has no weight of its own. Every assessment that
-- exists becomes its own category with the same name and weight, so no grade changes. If a name is used
-- already in the class, the second one gets a number. The old weights are kept in removed_data.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'programs' AND column_name = 'source') THEN
        RAISE EXCEPTION 'Nothing was changed. Run the earlier migrations first: 029 is missing.';
    END IF;
END;
$$;

LOCK TABLE public.assessments IN ACCESS EXCLUSIVE MODE;
INSERT INTO public.removed_data (source, data)
    SELECT '030 weights', jsonb_build_object('assessment_id', id, 'class_id', class_id, 'title', title, 'weight', weight) FROM public.assessments ORDER BY id;

CREATE TABLE public.grade_categories (
    id integer GENERATED ALWAYS AS IDENTITY,
    class_id integer NOT NULL,
    name character varying(100) NOT NULL,
    weight numeric NOT NULL,  -- 0.25 is 25%. The app keeps the total of a class at 100%, or at what it was before categories
    counting character varying(10) DEFAULT 'points' NOT NULL,  -- how its assessments count: by points, or equally
    display_order integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT grade_categories_pkey PRIMARY KEY (id),
    CONSTRAINT grade_categories_class_key UNIQUE (id, class_id),  -- for assessments, which check the class
    CONSTRAINT grade_categories_values_check CHECK (btrim(name) <> '' AND weight > 0 AND counting IN ('points', 'equal')),
    CONSTRAINT grade_categories_class_fkey FOREIGN KEY (class_id) REFERENCES public.classes(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX grade_categories_name_key ON public.grade_categories (class_id, lower(name));
CREATE TRIGGER set_updated_at BEFORE UPDATE ON public.grade_categories FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.assessments
    ADD COLUMN category_id integer,
    ADD COLUMN is_counted boolean DEFAULT true NOT NULL;

-- updated_at says when a teacher changed something, so it stays as it is
ALTER TABLE public.assessments DISABLE TRIGGER set_updated_at;
DO $$
DECLARE
    item record;
    wanted text;
    number integer;
    new_id integer;
BEGIN
    FOR item IN
        SELECT id, class_id, btrim(title) AS title, weight, row_number() OVER (PARTITION BY class_id ORDER BY date_given, title) AS place FROM public.assessments ORDER BY class_id, place
    LOOP
        wanted := item.title;
        number := 1;
        WHILE EXISTS (SELECT 1 FROM public.grade_categories WHERE class_id = item.class_id AND lower(name) = lower(wanted)) LOOP
            number := number + 1;
            wanted := left(item.title, 90) || ' (' || number || ')';
        END LOOP;
        INSERT INTO public.grade_categories (class_id, name, weight, display_order) VALUES (item.class_id, wanted, item.weight, item.place) RETURNING id INTO new_id;
        UPDATE public.assessments SET category_id = new_id WHERE id = item.id;
    END LOOP;
END;
$$;

ALTER TABLE public.assessments ENABLE TRIGGER set_updated_at;

-- Every class needs at least one category. A class without assessments gets the suggestions of a new class
INSERT INTO public.grade_categories (class_id, name, weight, display_order)
    SELECT c.id, s.name, s.weight, s.place FROM public.classes c
    CROSS JOIN (VALUES ('Quizzes', 0.25, 1), ('Projects', 0.25, 2), ('Midterm exam', 0.20, 3), ('Final exam', 0.30, 4)) AS s(name, weight, place)
    WHERE NOT EXISTS (SELECT 1 FROM public.assessments a WHERE a.class_id = c.id) ORDER BY c.id, s.place;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.assessments a LEFT JOIN public.grade_categories g ON g.id = a.category_id AND g.class_id = a.class_id AND g.weight = a.weight AND g.counting = 'points'
        WHERE g.id IS NULL OR (SELECT count(*) FROM public.assessments o WHERE o.category_id = a.category_id) <> 1
    ) THEN
        RAISE EXCEPTION 'Nothing was changed. An assessment did not get its own category with the same weight.';
    END IF;
END;
$$;

-- This also removes the rule that used the weight
ALTER TABLE public.assessments
    DROP COLUMN weight,
    ALTER COLUMN category_id SET NOT NULL,
    DROP CONSTRAINT IF EXISTS assessments_values_check,
    ADD CONSTRAINT assessments_category_fkey FOREIGN KEY (category_id, class_id) REFERENCES public.grade_categories(id, class_id) ON DELETE RESTRICT;
ALTER TABLE public.assessments ADD CONSTRAINT assessments_values_check CHECK (max_score > 0);
CREATE INDEX assessments_category_idx ON public.assessments (category_id);

COMMIT;
