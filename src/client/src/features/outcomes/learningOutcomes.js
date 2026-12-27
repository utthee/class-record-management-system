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
 * Class results for every LO, compared with the target that it uses. The average only counts
 * students who have a result, while the attainment is measured against everyone enrolled. Both
 * are null if nothing is scored.
 */
export function summarizeOutcomes({ data: students, learning_outcomes, high_scores }) {
  return learning_outcomes.map((outcome) => {
    const results = students.map((student) => resultOf(student, outcome.code)).filter((result) => result !== null);
    const reached = results.filter((result) => result >= outcome.target).length;
    const hasResults = results.length > 0;
    return {
      ...outcome,
      hasAssessment: students.some(({ clo_info }) => clo_info.some((o) => o.learning_outcome_code === outcome.code)),
      average: hasResults ? results.reduce((sum, result) => sum + result, 0) / results.length : null,
      reached,
      attainment: hasResults ? (reached / students[0].total_students) * 100 : null,
      isAffected: high_scores.some((score) => score.learning_outcomes.includes(outcome.code)),
    };
  });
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
