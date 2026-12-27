/** Results of learning outcomes (LOs) and their targets. Flask calculates the result of every student. */

/** 32 for 32.00 and 66.67 for 66.666. */
export const showPercent = (value) => `${Number(Number(value).toFixed(2))}%`;

/** Why a typed target can't be used, or undefined. Flask checks this again. */
export function targetError(text) {
  if (!/^\d+$/.test(text.trim())) return "Enter a whole number";
  const value = Number(text);
  return value < 1 || value > 100 ? "Enter a number from 1 to 100" : undefined;
}

const resultOf = ({ clo_info }, code) => clo_info.find((o) => o.learning_outcome_code === code)?.average_normalized ?? null;

/**
 * Every LO with what the page needs beside the result of the class. Flask computes that one, and only
 * counts students who have a result. It is null if nobody has one.
 */
export function describeOutcomes({ data: students, learning_outcomes, high_scores }) {
  return learning_outcomes.map((outcome) => ({
    ...outcome,
    hasAssessment: students.some(({ clo_info }) => clo_info.some((o) => o.learning_outcome_code === outcome.code)),
    isAffected: high_scores.some((score) => score.learning_outcomes.includes(outcome.code)),
  }));
}

/** The result of one student: { result, isBelow, isAffected }. */
export function studentResult(student, outcome, highScores) {
  const result = resultOf(student, outcome.code);
  return {
    result,
    isBelow: result !== null && result < outcome.target,
    // A score above its highest score makes this result too high, also when it is under 100%
    isAffected: highScores.some((score) => score.student_number === student.student_number && score.learning_outcomes.includes(outcome.code)),
  };
}
