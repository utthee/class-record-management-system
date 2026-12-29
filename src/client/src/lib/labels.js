import words from "./statusWords.json" with { type: "json" };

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

/**
 * What the status of a student is called: passed, failed, incomplete, and passing_so_far and failing_so_far while
 * counted work is missing. The words are only in statusWords.json, which Flask reads too, in src/grades/status_words.py.
 */
export const STATUS = words;

/** The status of a grade from Flask. */
export function statusOf({ final_grade, is_incomplete }) {
  if (is_incomplete || final_grade === null) return STATUS.incomplete;
  return Number(final_grade) <= 3 ? STATUS.passed : STATUS.failed;
}
