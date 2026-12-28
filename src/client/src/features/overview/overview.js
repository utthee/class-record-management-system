/** What the Overview says about the numbers from Flask, see src/overview/model.py. */
import { totalWeight } from "../../lib/assessments.js";
import { classUrl } from "../../lib/classes.js";
import { count, inShort } from "../../lib/count.js";
import { INCOMPLETE } from "../../lib/labels.js";
import { highScoreItem, oldZeroItem, weightItem } from "../grades/gradeAttention.js";

/** If the class has students, assessments and a score. Before that there is nothing to show but how to start. */
export const isStarted = ({ students, assessments, has_scores }) => students > 0 && assessments > 0 && has_scores;

/**
 * Everything to look at, the most serious first: [{ key, title, text, to, action }]. `to` is where the teacher can fix it.
 * There are only counts and no names of students, because a teacher may show this page on a projector.
 */
export function findAttention(data, classInfo) {
  const { attention, categories, learning_outcomes } = data;
  const to = (tab) => classUrl(classInfo, tab);
  const items = [];
  const hasStarted = isStarted(data); // before that, the setup steps say the rest
  const add = (key, title, text, address, action) => items.push({ key, title, text, to: address, action });

  const high = attention.high_scores;
  const first = high[0] && new URLSearchParams({ student: high[0].enrollment_id, assessment: high[0].title });
  items.push(...[
    weightItem(categories, classInfo),
    highScoreItem(high.length, `In ${inShort([...new Set(high.map(({ title }) => title))])}.`, { to: to(`grades?${first}`) }),
    oldZeroItem(attention.old_zeros, { to: to("grades?review=zeros") }),
  ].filter(Boolean));
  if (hasStarted) {
    for (const { id, title, students } of attention.missing) {
      add(`missing-${id}`, title, students === data.students ? "Nobody has a score yet" : `${count(students, "score")} missing`, to(`grades?${new URLSearchParams({ assessment: title })}`), "Enter scores");
    }
  }
  const { limit, over, at, near } = attention.absences;
  if (over + at + near > 0) {
    const parts = [[over, "over it"], [at, "at the limit"], [near, "near it"]].filter(([number]) => number > 0).map(([number, text]) => `${number} ${text}`);
    add("absences", `${count(over + at + near, "student")} near, at or over the absence limit`, `The limit is ${limit}: ${inShort(parts)}.`, to("attendance?view=results"), "Open attendance");
  }
  if (!hasStarted) return items;

  const unlinked = learning_outcomes.filter(({ assessments }) => assessments === 0);
  if (unlinked.length > 0) {
    add("outcomes", `${inShort(unlinked.map(({ code }) => `LO${code}`), 6)} ${unlinked.length === 1 ? "has" : "have"} no assessment that counts`, "Choose it in an assessment to see its result.", to("classwork"), "Open classwork");
  }
  if (learning_outcomes.length === 0) add("no-outcomes", "This class has no learning outcomes yet", "Scores and grades still work.", to("edit"), "Add outcomes");
  return items;
}

/** What is below the number of INC students. They have a grade so far, unless nothing of theirs is scored. */
export function includedText({ students, results: { passing, failing, incomplete } }) {
  const included = passing + failing - (students - incomplete);
  if (incomplete === 0 || included <= 0) return null;
  return `${included === incomplete ? "" : `${included} `}included in the numbers so far`;
}

/**
 * Why some students are INC, in one sentence. Null if nobody is, or if it is only for missing scores: the label of INC
 * and Needs attention say that already.
 */
export function whyIncomplete(data) {
  const { results, waiting, upcoming, categories, attention } = data;
  if (results.incomplete === 0) return null;
  const forAttendance = categories.find(({ is_attendance }) => is_attendance)?.name;
  const empty = waiting.filter((name) => name !== forAttendance);
  const reasons = [
    ...(attention.missing.length > 0 ? ["scores are missing"] : []),
    ...(upcoming > 0 ? [`${count(upcoming, "assessment is", "assessments are")} still ahead`] : []),
    ...(empty.length > 0 ? [`${inShort(empty)} ${empty.length === 1 ? "has" : "have"} no work that counts yet`] : []),
    ...(waiting.includes(forAttendance) ? ["some attendance is not marked"] : []),
  ];
  if (reasons.length === 1 && attention.missing.length > 0 && includedText(data)) return null;
  return `${count(results.incomplete, "student is", "students are")} ${INCOMPLETE}, because ${inShort(reasons, 4)}.`;
}

/**
 * The bars: how many students have each final grade. While nobody has one, these are the grades so far,
 * so the teacher still sees how the class is doing.
 */
export function gradeBars({ grades, results }) {
  const isSoFar = grades.every(({ students }) => students === 0);
  const bars = grades.map(({ final_grade, students, so_far }) => ({ grade: Number(final_grade).toFixed(2), students: isSoFar ? so_far : students }));
  return { isSoFar, bars, most: Math.max(1, ...bars.map(({ students }) => students), isSoFar ? 0 : results.incomplete) };
}

/** What a new class needs, in this order. */
export function setupSteps(data, classInfo) {
  const { students, assessments, has_scores: hasScores } = data;
  const to = (tab) => classUrl(classInfo, tab);
  return [
    { title: "Add students", text: students > 0 ? `${count(students, "student")} in this class` : "Type them in or import a list.", to: to("people"), action: "Add students", isDone: students > 0 },
    { title: "Set categories", text: "How much each kind of work counts. You can keep the ones it starts with.", to: to("categories"), action: "Edit categories", isDone: assessments > 0 && totalWeight(data.categories) === 100 },
    { title: "Add assessments", text: assessments > 0 ? count(assessments, "assessment") : "Each exam, quiz or activity.", to: to("classwork"), action: "Add assessments", isDone: assessments > 0 },
    { title: "Enter scores", text: "Type them in like in a spreadsheet.", to: to("grades"), action: "Enter scores", isDone: hasScores },
  ];
}
