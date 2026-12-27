-- Made-up data for trying out the app. None of these students are real.

INSERT INTO public.terms (academic_year, semester) VALUES
    ('2025-2026', 1), ('2025-2026', 2), ('2025-2026', 3),
    ('2026-2027', 1), ('2026-2027', 2), ('2026-2027', 3);

-- Without a name, an admin sees them as "Needs setup"
INSERT INTO public.programs (code) VALUES ('BSCS'), ('BSIT');

INSERT INTO public.students (student_number, first_name, last_name, year_level, program_id, email)
SELECT number, 'Sample', last_name, year_level, p.id, email FROM (VALUES
    ('2099-0001', 'Aquino', 3, 'BSCS', 'sample.aquino@example.com'),
    ('2099-0002', 'Bautista', 3, 'BSCS', 'sample.bautista@example.com'),
    ('2099-0003', 'Cruz', 2, 'BSIT', 'sample.cruz@example.com'),
    ('2099-0004', 'Dizon', 2, 'BSIT', 'sample.dizon@example.com'),
    ('2099-0005', 'Enriquez', 1, 'BSCS', 'sample.enriquez@example.com')
) AS sample (number, last_name, year_level, program, email) JOIN public.programs p ON p.code = program ORDER BY number;
