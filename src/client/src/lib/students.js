export const sortStudents = (students) =>
  [...students].sort((a, b) => a.last_name.localeCompare(b.last_name) || a.first_name.localeCompare(b.first_name));

/** Every word typed must appear in the name, ID, program or email. */
export function matchesStudent(student, search) {
  const text = [student.first_name, student.last_name, student.student_number, student.program_code, student.email]
    .join(" ")
    .toLowerCase();
  return search.toLowerCase().split(/[\s,]+/).every((word) => text.includes(word));
}

const FIELDS = ["student_number", "first_name", "last_name", "year_level", "program_code", "email"];

/** The details of a student as text, for a form. */
export const studentValues = (student) => Object.fromEntries(FIELDS.map((name) => [name, String(student[name] ?? "")]));

export const cleanStudent = (values) => Object.fromEntries(FIELDS.map((name) => [name, values[name].trim()]));

const isBlank = (text) => text.trim() === "";

/** What is wrong in the form. Flask checks the same things. */
export const studentErrors = (values) => ({
  student_number: isBlank(values.student_number) ? "Enter the student ID" : undefined,
  first_name: isBlank(values.first_name) ? "Enter the first name" : undefined,
  last_name: isBlank(values.last_name) ? "Enter the last name" : undefined,
  year_level: /^[1-9]$/.test(values.year_level.trim()) ? undefined : "Enter a year from 1 to 9",
  email: /^\S+@\S+\.\S+$/.test(values.email.trim()) ? undefined : "Enter a complete email address",
});
