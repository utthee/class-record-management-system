import re

from ..utils.change_log import add_to_log, find_changes
from ..utils.class_grades import lock_section
from ..database import db_cursor, execute_query, FetchMode
from ..utils.errors import ApiError
from psycopg2.errors import ForeignKeyViolation, UniqueViolation

#Rows of enrolls together with the section they belong to
ENROLLED_SECTIONS = """
    enrolls e JOIN section s
    ON s.section_code = e.section_code
    AND s.subject_code = e.subject_code
    AND s.academic_year = e.academic_year
    AND s.semester = e.semester
"""

#The date of an email change, or NULL if this teacher has already dismissed it.
#st is the student, and the parameter is the ID of the teacher
EMAIL_NOTICE = """
    CASE WHEN EXISTS (
      SELECT 1 FROM dismissed_email_notice d
      WHERE d.student_id = st.student_id AND d.user_id = %s AND d.email_changed_at >= st.email_changed_at
    ) THEN NULL ELSE st.email_changed_at END AS email_changed_at
"""

#is_shared: also in a class of another teacher, so the details can't be edited. A deleted
#class counts too, because it can be restored
def get_section_students(user_id, sec_code, subject_code, a_year, sem):
  return execute_query(
    f"""
    SELECT st.student_id, st.first_name, st.last_name, st.year_level, st.program_code, st.email,
    {EMAIL_NOTICE}, EXISTS (
      SELECT 1 FROM {ENROLLED_SECTIONS}
      WHERE e.student_id = st.student_id AND s.user_id <> %s
    ) AS is_shared
    FROM students st JOIN enrolls e
    ON st.student_id = e.student_id
    WHERE e.section_code = %s
    AND e.subject_code = %s
    AND e.academic_year = %s
    AND e.semester = %s
    """,
    params=(user_id, user_id, sec_code, subject_code, a_year, sem),
    fetch=FetchMode.ALL,
    as_dict=True
  )

#Basically Delete student from section
#Will not delete student from student table
def unenroll_student(student_id, sec_code, subject_code, a_year, sem):
  with db_cursor() as cursor:
    lock_section(cursor, (sec_code, subject_code, a_year, sem))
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
def enroll_student(student_id, section_code, subject_code, a_year, sem):
  try:
    enroll_by_import([student_id], section_code, subject_code, a_year, sem)
  except ForeignKeyViolation:
    raise ApiError(f"Student {student_id} does not exist in the database.", 404)
  except UniqueViolation:
    raise ApiError(f"Student {student_id} is already enrolled.", 409)

#Grades may only be emailed to students in the teacher's own sections
def get_taught_emails(user_id):
  rows = execute_query(
    f"""
    SELECT DISTINCT lower(st.email)
    FROM {ENROLLED_SECTIONS} JOIN students st ON st.student_id = e.student_id
    WHERE s.user_id = %s AND s.deleted_at IS NULL
    """,
    params=(user_id,),
    fetch=FetchMode.ALL
  )
  return {row[0] for row in rows}

STUDENT_FIELDS = {
  "student_id": "Student ID",
  "first_name": "First name",
  "last_name": "Last name",
  "year_level": "Year level",
  "program_code": "Program",
  "email": "Email"
}

#Clean the details of a student. Only the program may be empty
def clean_details(details):
  cleaned = {field: str(details.get(field) or "").strip() for field in STUDENT_FIELDS}
  for field, label in STUDENT_FIELDS.items():
    if not cleaned[field] and field != "program_code":
      raise ApiError(f"{label} cannot be empty.")
  if not cleaned["year_level"].isdecimal():
    raise ApiError("Year level must be a number.")
  if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned["email"]):
    raise ApiError("Enter a complete email address.")
  return {**cleaned, "year_level": int(cleaned["year_level"]), "program_code": cleaned["program_code"] or None}

def update_details(cursor, original_id, details):
  try:
    cursor.execute(
      f"UPDATE students SET {', '.join(f'{field} = %s' for field in STUDENT_FIELDS)} WHERE student_id = %s",
      (*(details[field] for field in STUDENT_FIELDS), original_id)
    )
  except UniqueViolation:
    raise ApiError("Student ID and Email must be unique.", 409)

#A correction by an admin or the maintainer. It is logged, and the teachers of the
#student are told when the email changed. current is what the person saw
def correct_details(cursor, current, details, changed_by=None):
  cursor.execute("SELECT * FROM students WHERE student_id = %s FOR UPDATE", (current["student_id"],))
  if cursor.fetchone() != current:
    raise ApiError("This student was changed by someone else just now. Try again.", 409)
  changes = find_changes(current, details, STUDENT_FIELDS)
  update_details(cursor, current["student_id"], details)
  if "email" in changes:
    cursor.execute("UPDATE students SET email_changed_at = now() WHERE student_id = %s", (details["student_id"],))
  add_to_log(cursor, "correct_student", current["student_id"], changes, changed_by)

#Student details are used by every section the student is in. A teacher may only
#edit them if the student is in their sections and in no other teacher's section
def edit_student(user_id, original_id, details):
  details = clean_details(details)
  with db_cursor() as cursor:
    # The lock keeps another teacher from adding the student during the edit
    cursor.execute("SELECT 1 FROM students WHERE student_id = %s FOR UPDATE", (original_id,))
    cursor.execute(
      f"SELECT s.user_id, s.deleted_at FROM {ENROLLED_SECTIONS} WHERE e.student_id = %s",
      (original_id,)
    )
    classes = cursor.fetchall()
    teachers = {teacher for teacher, _ in classes}
    if (user_id, None) not in classes:
      raise ApiError("Student not found in your sections.", 404)
    if teachers != {user_id}:
      raise ApiError(
        "This student is also in another teacher's class, so you can't change their details. "
        "Ask an administrator to correct them.", 403
      )
    # The teacher knows about their own change, so an older notice is not needed
    cursor.execute(
      "UPDATE students SET email_changed_at = NULL WHERE student_id = %s AND email <> %s",
      (original_id, details["email"])
    )
    update_details(cursor, original_id, details)

#Hide the notice for one teacher. email is the address that the teacher saw
def dismiss_email_notice(user_id, student_id, email):
  with db_cursor(as_dict=True) as cursor:
    # The lock keeps the email from changing again before this is saved
    cursor.execute("SELECT email, email_changed_at FROM students WHERE student_id = %s FOR SHARE", (student_id,))
    student = cursor.fetchone()
    cursor.execute(
      f"SELECT 1 FROM {ENROLLED_SECTIONS} WHERE e.student_id = %s AND s.user_id = %s AND s.deleted_at IS NULL LIMIT 1",
      (student_id, user_id)
    )
    if student is None or cursor.fetchone() is None:
      raise ApiError("Student not found in your sections.", 404)
    if student["email"] != email:
      raise ApiError("The email has changed again. Refresh the page to see the new address.", 409)
    if student["email_changed_at"] is None:
      return
    cursor.execute(
      """
      INSERT INTO dismissed_email_notice (user_id, student_id, email_changed_at) VALUES (%s, %s, %s)
      ON CONFLICT (user_id, student_id) DO UPDATE SET email_changed_at = EXCLUDED.email_changed_at
      """,
      (user_id, student_id, student["email_changed_at"])
    )

def get_student_by_id(student_id):
  return execute_query(
    "SELECT * FROM students WHERE student_id = %s",
    params=(student_id,),
    fetch=FetchMode.ONE,
    as_dict=True
  )

#students are list of student IDs
#The list of student IDs are from the filtering of viable_students function
#A new student has no scores yet, so there is no grade to save
def enroll_by_import(students, section_code, subject_code, a_year, sem):
  with db_cursor() as cursor:
    # An assessment added at the same moment would miss the new students
    lock_section(cursor, (section_code, subject_code, a_year, sem))
    cursor.executemany(
      "INSERT INTO enrolls (student_id, section_code, subject_code, academic_year, semester) VALUES (%s, %s, %s, %s, %s)",
      [(student, section_code, subject_code, a_year, sem) for student in students]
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
