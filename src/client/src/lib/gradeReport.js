import { api } from "../api/client";
import { sortStudents } from "./students";

/**
 * Final grades for printing and email. They are read again from the server, so
 * the report has what is saved, including changes made in another window.
 * `minimums` is the grading scale, and `missing` lists the work of a student that is not scored yet.
 */
export async function loadReport(section) {
  const [record, { assessments }] = await Promise.all([
    api.get("/api/class_record", section),
    api.get("/api/section/assessments", section),
  ]);
  if (!record.class_records) throw new Error("This class has no grades to report yet.");
  return { assessments, students: sortStudents(record.class_records), minimums: record.grading_scale.minimums };
}
