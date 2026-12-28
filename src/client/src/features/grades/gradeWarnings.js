import { totalWeight } from "../../lib/assessments.js";
import { finalGrade, INCOMPLETE } from "../../lib/labels.js";

export const countOf = (count) => `${count} ${count === 1 ? "student" : "students"}`;

/**
 * What to confirm before printing, exporting or emailing. Returns a list of sentences. `missing` is how many counted scores
 * the incomplete students do not have. `showsSoFar` is false for the Report of Grades, which has only final grades.
 */
export function gradeWarnings({ categories, incomplete, missing, oldZeros, highScores = 0, showsSoFar = true }) {
  const total = totalWeight(categories);
  const warnings = [];
  if (total !== 100) {
    warnings.push(`Weights add up to ${total}%, not 100%, so these percentages are too ${total < 100 ? "low" : "high"}.`);
  }
  if (incomplete > 0) {
    const reason = missing === 0 ? "some counted work or attendance is not there yet" : missing === 1 ? "1 score is missing" : `${missing} scores are missing`;
    warnings.push(`${countOf(incomplete)} will have ${INCOMPLETE} as the ${finalGrade}, because ${reason}.${showsSoFar ? " The result so far is beside it." : ""}`);
  }
  if (oldZeros > 0) {
    warnings.push(`${oldZeros} old ${oldZeros === 1 ? "zero is" : "zeros are"} not reviewed yet and ${oldZeros === 1 ? "counts" : "count"} as 0.`);
  }
  if (highScores > 0) {
    warnings.push(`${highScores} ${highScores === 1 ? "score is" : "scores are"} above the highest score, so ${highScores === 1 ? "a grade" : "some grades"} may be wrong. Correct ${highScores === 1 ? "it" : "them"} first.`);
  }
  return warnings;
}
