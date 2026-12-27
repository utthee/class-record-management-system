-- SAMPLE program outcomes, only for trying the app on a test database.
-- The texts are placeholders and not the real outcomes of any program.
-- It refuses to run on the database "mcs".

DO $$
BEGIN
    IF current_database() = 'mcs' THEN
        RAISE EXCEPTION 'These are samples for a test database. Nothing was added to mcs.';
    END IF;
END;
$$;

INSERT INTO public.programs (code, name) VALUES
    ('BSCS', 'SAMPLE BS Computer Science'),
    ('BSIT', 'SAMPLE BS Information Technology')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

-- Without a program, an outcome is one of general education (GE)
INSERT INTO public.outcomes (program_id, code, description, display_order, is_active)
SELECT p.id, sample.code, description, display_order, is_active FROM (VALUES
    ('BSCS', 'PO1', 'SAMPLE: Use computing knowledge to solve problems', 1, true),
    ('BSCS', 'PO2', 'SAMPLE: Design and build software', 2, true),
    ('BSCS', 'PO3', 'SAMPLE: Work well in a team', 3, true),
    ('BSCS', 'PO4', 'SAMPLE: An outcome that is not used anymore', 4, false),
    ('BSIT', 'PO1', 'SAMPLE: Set up and support computer systems', 1, true),
    ('BSIT', 'PO2', 'SAMPLE: Explain technical work clearly', 2, true),
    (NULL, 'GEO1', 'SAMPLE: Think critically about everyday questions', 1, true),
    (NULL, 'GEO2', 'SAMPLE: Write and speak clearly', 2, true)
) AS sample (program, code, description, display_order, is_active) LEFT JOIN public.programs p ON p.code = program;
