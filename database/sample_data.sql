-- Made-up data for trying out the app. None of these students are real.

INSERT INTO public.offering_schedule (academic_year, semester) VALUES
    ('2025-2026', 1), ('2025-2026', 2), ('2025-2026', 3),
    ('2026-2027', 1), ('2026-2027', 2), ('2026-2027', 3);

INSERT INTO public.students (student_id, first_name, last_name, year_level, program_code, email) VALUES
    ('2099-0001', 'Sample', 'Aquino', 3, 'BSCS', 'sample.aquino@example.com'),
    ('2099-0002', 'Sample', 'Bautista', 3, 'BSCS', 'sample.bautista@example.com'),
    ('2099-0003', 'Sample', 'Cruz', 2, 'BSIT', 'sample.cruz@example.com'),
    ('2099-0004', 'Sample', 'Dizon', 2, 'BSIT', 'sample.dizon@example.com'),
    ('2099-0005', 'Sample', 'Enriquez', 1, 'BSCS', 'sample.enriquez@example.com');
