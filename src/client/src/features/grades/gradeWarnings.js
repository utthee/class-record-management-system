import { totalWeight } from "../../lib/assessments.js";
import { finalGrade, INCOMPLETE } from "../../lib/labels.js";

export const countOf = (count) => `${count} ${count === 1 ? "student" : "students"}`;

/** What to confirm before printing, exporting or emailing. Returns a list of sentences. */
export function gradeWarnings({ categories, incomplete, oldZeros, highScores = 0 }) {
  const total = totalWeight(categories);
  const warnings = [];
  if (total !== 100) {
    warnings.push(`Weights add up to ${total}%, not 100%, so these percentages are too ${total < 100 ? "low" : "high"}.`);
  }
  if (incomplete > 0) {
    warnings.push(`${countOf(incomplete)} ${incomplete === 1 ? "has" : "have"} work that is not scored yet. Their ${finalGrade} will be ${INCOMPLETE}, with the result so far beside it.`);
  }
  if (oldZeros > 0) {
    warnings.push(`${oldZeros} old ${oldZeros === 1 ? "zero is" : "zeros are"} not reviewed yet and ${oldZeros === 1 ? "counts" : "count"} as 0.`);
  }
  if (highScores > 0) {
    warnings.push(`${highScores} ${highScores === 1 ? "score is" : "scores are"} above the highest score, so ${highScores === 1 ? "a grade" : "some grades"} may be wrong. Correct ${highScores === 1 ? "it" : "them"} first.`);
  }
  return warnings;
}
