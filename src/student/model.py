from ..database import db_cursor, execute_query, FetchMode
from ..utils.errors import ApiError
from psycopg2.errors import ForeignKeyViolation, UniqueViolation, NotNullViolation

def get_section_students(sec_code, subject_code, a_year, sem):
  return execute_query(
    """
    SELECT s.* FROM students s JOIN enrolls e
    ON s.student_id = e.student_id
    WHERE e.section_code = %s
    AND e.subject_code = %s
    AND e.academic_year = %s
    AND e.semester = %s
    """,
    params=(sec_code, subject_code, a_year, sem),
    fetch=FetchMode.ALL,
    as_dict=True
  )

#Basically Delete student from section
#Will not delete student from student table
def unenroll_student(student_id, sec_code, subject_code, a_year, sem):
  with db_cursor() as cursor:
    cursor.execute(
      """
      DELETE FROM enrolls
      WHERE student_id = %s AND
      section_code = %s AND
      subject_code = %s AND
      academic_year = %s AND
      semester = %s
      """,
      (student_id, sec_code, subject_code, a_year, sem)
    )
    if cursor.rowcount == 0:
      raise ApiError(f"Student {student_id} is not enrolled in this section.", 404)

#Add student to current section
#Will not add student to the student Table
def enroll_student(student_id, section_code, subject_code, a_year, sem, grade=0):
  try:
    enroll_by_import([student_id], section_code, subject_code, a_year, sem, grade)
  except ForeignKeyViolation:
    raise ApiError(f"Student {student_id} does not exist in the database.", 404)
  except UniqueViolation:
    raise ApiError(f"Student {student_id} is already enrolled.", 409)

#Student details are shared by every section, so only allow
#a teacher to edit students who are enrolled in one of their sections
def teaches_student(user_id, student_id):
  return execute_query(
    """
    SELECT 1 FROM enrolls e JOIN section s
    ON s.section_code = e.section_code
    AND s.subject_code = e.subject_code
    AND s.academic_year = e.academic_year
    AND s.semester = e.semester
    WHERE s.user_id = %s AND e.student_id = %s
    LIMIT 1
    """,
    params=(user_id, student_id),
    fetch=FetchMode.ONE
  ) is not None

#Grades may only be emailed to students in the teacher's own sections
def get_taught_emails(user_id):
  rows = execute_query(
    """
    SELECT DISTINCT lower(st.email) FROM students st
    JOIN enrolls e ON e.student_id = st.student_id
    JOIN section s
    ON s.section_code = e.section_code
    AND s.subject_code = e.subject_code
    AND s.academic_year = e.academic_year
    AND s.semester = e.semester
    WHERE s.user_id = %s
    """,
    params=(user_id,),
    fetch=FetchMode.ALL
  )
  return {row[0] for row in rows}

#Will edit the student in the student table
def edit_student(original_id, student_id, first_name, last_name, year_level, program_code, email):
  required = {
    "Student ID": student_id,
    "First name": first_name,
    "Last name": last_name,
    "Year level": year_level,
    "Email": email
  }
  for label, value in required.items():
    if not str(value or "").strip():
      raise ApiError(f"{label} cannot be empty.")
  if not str(year_level).strip().isdecimal():
    raise ApiError("Year level must be a number.")

  try:
    execute_query(
      """
      UPDATE students SET
      student_id = %s,
      first_name = %s,
      last_name = %s,
      year_level = %s,
      program_code = %s,
      email = %s
      WHERE student_id = %s
      """,
      params=(student_id, first_name, last_name, year_level, program_code, email, original_id)
    )
  except UniqueViolation:
    raise ApiError("Student ID and Email must be unique.", 409)
  except NotNullViolation:
    raise ApiError("Field must be filled.")

def get_student_by_id(student_id):
  return execute_query(
    "SELECT * FROM students WHERE student_id = %s",
    params=(student_id,),
    fetch=FetchMode.ONE,
    as_dict=True
  )

#students are list of student IDs
#The list of student IDs are from the filtering of viable_students function
def enroll_by_import(students, section_code, subject_code, a_year, sem, grade=0):
  with db_cursor() as cursor:
    cursor.executemany(
      "INSERT INTO enrolls (student_id, section_code, subject_code, academic_year, semester, grade) VALUES (%s, %s, %s, %s, %s, %s)",
      [(student, section_code, subject_code, a_year, sem, grade) for student in students]
    )

# Check viable and non-viable students
def viable_students(students, section_code, subject_code, a_year, sem):
  if not students:
    return [], [], []

  with db_cursor() as cursor:
    cursor.execute("SELECT student_id FROM students WHERE student_id = ANY(%s)", (students,))
    exist_students = {row[0] for row in cursor.fetchall()}

    cursor.execute(
      """
      SELECT student_id FROM enrolls
      WHERE section_code = %s AND
            subject_code = %s AND
            academic_year = %s AND
            semester = %s
      """,
      (section_code, subject_code, a_year, sem)
    )
    all_enrolled = {row[0] for row in cursor.fetchall()}

  non_existent_students = list(set(students) - exist_students)
  already_enrolled = list(exist_students & all_enrolled)
  viable = list(exist_students - all_enrolled)

  return viable, already_enrolled, non_existent_students

# Only the name and ID, because these students may not be in the teacher's classes
def get_viable_students_data(students):
  if not students:
    return []

  return execute_query(
    """
    SELECT student_id, first_name, last_name
    FROM students
    WHERE student_id = ANY(%s)
    """,
    params=(students,),
    fetch=FetchMode.ALL,
    as_dict=True
  )
