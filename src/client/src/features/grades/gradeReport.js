import { api } from "../../api/client";
import { classApi } from "../../lib/classes";
import { sortStudents } from "../../lib/students";

/**
 * Final grades for printing and email. They are read again from the server, so
 * the report has what is saved, including changes made in another window.
 * `minimums` is the grading scale. `attendance` is null if it was not asked for.
 */
export async function loadReport(classInfo, withAttendance = false) {
  const [record, { assessments, categories }, attendance] = await Promise.all([
    api.get(classApi(classInfo, "grades")),
    api.get(classApi(classInfo, "assessments")),
    withAttendance ? api.get(classApi(classInfo, "attendance")) : null,
  ]);
  if (!record.class_records) throw new Error("This class has no grades to report yet.");
  return { assessments, categories, students: sortStudents(record.class_records), minimums: record.grading_scale.minimums, attendance: attendance && { ...attendance, students: sortStudents(attendance.students) } };
}
