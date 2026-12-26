export const sortStudents = (students) =>
  [...students].sort((a, b) => a.last_name.localeCompare(b.last_name) || a.first_name.localeCompare(b.first_name));

/** Every word typed must appear in the name, ID, program or email. */
export function matchesStudent(student, search) {
  const text = [student.first_name, student.last_name, student.student_id, student.program_code, student.email]
    .join(" ")
    .toLowerCase();
  return search.toLowerCase().split(/[\s,]+/).every((word) => text.includes(word));
}
