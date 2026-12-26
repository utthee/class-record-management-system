from ..database import db_cursor, execute_query, FetchMode
from ..utils.errors import ApiError
from ..utils.validation import read_score

def get_class_record(section_code, subject_code, academic_year, semester):
    section = (section_code, subject_code, academic_year, semester)

    with db_cursor(as_dict=True) as cursor:
        cursor.execute(
            "SELECT title, weight, max_score FROM assessment WHERE "
            "section_code = %s AND "
            "subject_code = %s AND "
            "academic_year = %s AND "
            "semester = %s ORDER BY date_taken, title",
            section
        )
        asmts = cursor.fetchall()

        if not asmts:
            return {
                'class_records': None,
                'assessments': None,
                'columns': None
            }

        cursor.execute(
            "SELECT s.student_id, s.first_name, s.last_name, s.email, t.title, t.score "
            "FROM students AS s "
            "JOIN takes AS t ON t.student_id = s.student_id "
            "WHERE "
            "t.section_code = %s AND t.subject_code = %s AND "
            "t.academic_year = %s AND t.semester = %s "
            "ORDER BY s.last_name, s.first_name, s.student_id",
            section
        )
        scores = cursor.fetchall()

    # Build one row per student with one entry per assessment title. Titles are
    # always in title case, so they never clash with the lowercase keys below.
    records = {}
    for row in scores:
        record = records.setdefault(row['student_id'], {
            'student_id': row['student_id'],
            'first_name': row['first_name'],
            'last_name': row['last_name'],
            'email': row['email'],
            **{a['title']: None for a in asmts}
        })
        record[row['title']] = row['score']

    columns = [
        {'title' : 'STUDENT ID', 'key' : 'student_id'},
        {'title' : 'FIRST NAME', 'key' : 'first_name'},
        {'title' : 'LAST NAME', 'key' : 'last_name'}
    ]
    for a in asmts:
        columns.append({"title": f"{a['title']} ({a['max_score']}) ({round(a['weight'] * 100)}%)", "key": a['title']})

    columns += [
        {'title' : 'PERCENTAGE', 'key' : 'percentage'},
        {'title' : 'GWA', 'key' : 'gwa'},
        {'title' : 'EMAIL', 'key' : 'email'},
    ]

    return {
        'class_records': list(records.values()) or None,
        'assessments': {
            a['title']: {'weight': a['weight'], 'max_score': a['max_score']}
            for a in asmts
        },
        'columns': columns
    }

def update_class_record(
    section_code: str,
    subject_code: str,
    academic_year: str,
    semester: str,
    asmt_title: str,
    data: dict,
    percentage: float,
    student_id: str
    ):
    """Save one score together with the student's new overall grade."""
    section = (section_code, subject_code, academic_year, semester)

    with db_cursor() as cursor:
        # The lock keeps the highest score from changing until the score is saved
        cursor.execute(
            "SELECT max_score FROM assessment WHERE "
            "section_code = %s AND "
            "subject_code = %s AND "
            "academic_year = %s AND "
            "semester = %s AND "
            "title = %s FOR SHARE",
            (*section, asmt_title)
        )
        assessment = cursor.fetchone()
        if assessment is None:
            raise ApiError("Student or assessment not found in this section.", 404)
        asmt_score = read_score(data, max_score=assessment[0])

        cursor.execute(
            "UPDATE takes SET "
            "score = %s "
            "WHERE "
            "section_code = %s AND "
            "subject_code = %s AND "
            "academic_year = %s AND "
            "semester = %s AND "
            "student_id = %s AND "
            "title = %s",
            # A cleared cell counts as zero, same as in the grade computation
            (asmt_score or 0, *section, student_id, asmt_title)
        )
        if cursor.rowcount == 0:
            raise ApiError("Student or assessment not found in this section.", 404)

        cursor.execute(
            "UPDATE enrolls SET "
            "grade = %s "
            "WHERE "
            "section_code = %s AND "
            "subject_code = %s AND "
            "academic_year = %s AND "
            "semester = %s AND "
            "student_id = %s",
            (percentage, *section, student_id)
        )

def get_clo(section_code, subject_code, academic_year, semester):
    return execute_query(
        "SELECT * FROM learning_outcome WHERE "
        "section_code = %s AND "
        "subject_code = %s AND "
        "academic_year = %s AND "
        "semester = %s",
        params=(section_code, subject_code, academic_year, semester),
        fetch=FetchMode.ALL,
        as_dict=True
    )

def get_data_for_achievement(section_code, subject_code, academic_year, semester):
    query = """
        WITH current_takes AS (
            SELECT *
            FROM takes
            WHERE section_code = %s
              AND academic_year = %s
              AND semester = %s
              AND subject_code = %s
        ),
        clo_agg AS (
            SELECT
                alo.learning_outcome_code,
                ct.student_id,
                JSON_AGG(
                    JSON_BUILD_OBJECT(
                        'title', ct.title,
                        'score', ct.score,
                        'max_score', a.max_score,
                        'normalized', (ct.score / a.max_score) * 100
                    )
                ) AS assessments,
                AVG((ct.score / a.max_score) * 100) AS avg_normalized
            FROM assessment_learning_outcome alo
            JOIN current_takes ct
                ON ct.title = alo.title
                AND ct.section_code = alo.section_code
                AND ct.academic_year = alo.academic_year
                AND ct.semester = alo.semester
                AND ct.subject_code = alo.subject_code
            JOIN assessment a
                ON a.title = ct.title
                AND a.section_code = ct.section_code
                AND a.academic_year = ct.academic_year
                AND a.semester = ct.semester
                AND a.subject_code = ct.subject_code
            GROUP BY alo.learning_outcome_code, ct.student_id
        )
        SELECT
            st.student_id,
            st.first_name,
            st.last_name,
            COALESCE(en.total_students, 0) AS total_students,
            COALESCE(JSON_AGG(
                JSON_BUILD_OBJECT(
                    'learning_outcome_code', c.learning_outcome_code,
                    'average_normalized', c.avg_normalized,
                    'assessments', c.assessments
                )
            ) FILTER (WHERE c.learning_outcome_code IS NOT NULL), '[]') AS clo_info
        FROM students st
        JOIN current_takes t ON st.student_id = t.student_id
        LEFT JOIN clo_agg c ON c.student_id = st.student_id
        LEFT JOIN (
            SELECT section_code, academic_year, semester, subject_code, COUNT(*) AS total_students
            FROM enrolls
            GROUP BY section_code, academic_year, semester, subject_code
        ) en
            ON en.section_code = %s
            AND en.academic_year = %s
            AND en.semester = %s
            AND en.subject_code = %s
        GROUP BY st.student_id, st.first_name, st.last_name, en.total_students
        ORDER BY st.last_name, st.first_name;
    """
    section = (section_code, academic_year, semester, subject_code)

    return execute_query(query, params=section * 2, fetch=FetchMode.ALL, as_dict=True)
