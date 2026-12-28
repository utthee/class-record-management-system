import { api } from "../../api/client";
import { classApi } from "../../lib/classes";
import { sortStudents } from "../../lib/students";

/**
 * Final grades for printing and email. They are read again from the server, so
 * the report has what is saved, including changes made in another window.
 * `minimums` is the grading scale.
 */
export async function loadReport(classInfo) {
  const [record, { assessments, categories }] = await Promise.all([
    api.get(classApi(classInfo, "grades")),
    api.get(classApi(classInfo, "assessments")),
  ]);
  if (!record.class_records) throw new Error("This class has no grades to report yet.");
  return { assessments, categories, students: sortStudents(record.class_records), minimums: record.grading_scale.minimums };
}
