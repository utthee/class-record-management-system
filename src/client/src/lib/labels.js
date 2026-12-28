/** What the app calls the grade from 1.00 to 5.00. Change it here and it changes everywhere. */
export const FINAL_GRADE = "Final grade";

/** The same, in the middle of a sentence. */
export const finalGrade = "final grade";

/**
 * Flask sends INC as the final grade while counted work is missing. The percentage and grade_so_far are then
 * only the current result, and always say so.
 */
export const INCOMPLETE = "INC";
export const GRADE_SO_FAR = "Grade so far";
export const soFar = (value) => `${value} so far`;

/** The status of a grade from Flask. Excel uses the same words, see status_of in class_workbook.py. */
export function statusOf({ final_grade, is_incomplete }) {
  if (is_incomplete) return "Incomplete";
  return Number(final_grade) <= 3 ? "Passing" : "Failed";
}
