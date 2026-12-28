/** What to fix in the grades of a class. The Overview and the Grades tab say it in the same words, see AttentionList.jsx. */
import { totalWeight } from "../../lib/assessments.js";
import { classUrl } from "../../lib/classes.js";
import { count, inShort } from "../../lib/count.js";

/** An item if the weights are not 100%, or null. */
export function weightItem(categories, classInfo) {
  const total = totalWeight(categories);
  if (total === 100) return null;
  return { key: "weights", title: `Weights add up to ${total}%, not 100%`, text: `Final percentages are too ${total < 100 ? "low" : "high"} until this is fixed.`, to: classUrl(classInfo, "categories"), action: "Edit categories" };
}

/** An item if there are scores above the highest score, or null. */
export function highScoreItem(number, text, target) {
  return number === 0 ? null : { key: "high", title: `${count(number, "score is", "scores are")} above the highest score`, text, action: "Correct", ...target };
}

/** The same with the names of students, so only for pages that show names already. */
export const namedHighScoreItem = (scores, nameOf, onCorrect) => highScoreItem(
  scores.length,
  `${inShort(scores.map(({ student_number, title, score, max_score }) => `${nameOf(student_number)} (${title}: ${score} out of ${max_score})`))}.`,
  { onAction: () => onCorrect(scores[0]) },
);

/** An item if there are old zeros that may be missing scores, or null. */
export function oldZeroItem(number, target) {
  if (number === 0) return null;
  const isOne = number === 1;
  return { key: "zeros", title: `${count(number, "old zero", "old zeros")} to review`, text: `${isOne ? "It may be a missing score, and counts" : "They may be missing scores, and count"} as 0 for now.`, action: "Review", ...target };
}
