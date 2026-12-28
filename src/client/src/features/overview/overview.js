/** What the Overview says about the numbers from Flask, see src/overview/model.py. */
import { totalWeight } from "../../lib/assessments.js";
import { classUrl } from "../../lib/classes.js";
import { count } from "../../lib/count.js";
import { INCOMPLETE } from "../../lib/labels.js";
import { warningText } from "../attendance/attendance.js";

const NAMES = 3; // in one line
const MISSING = 3; // assessments with missing scores, before Show more

/** "A, B and C", or "A, B, C and 4 more". */
export function inShort(names, most = NAMES) {
  const shown = names.slice(0, most);
  if (names.length > most) return `${shown.join(", ")} and ${names.length - most} more`;
  return shown.length < 2 ? shown.join("") : `${shown.slice(0, -1).join(", ")} and ${shown.at(-1)}`;
}

/** If the class has students, assessments and a score. Before that there is nothing to show but how to start. */
export const isStarted = ({ students, assessments, has_scores }) => students > 0 && assessments > 0 && has_scores;

/** Everything to look at: [{ key, title, text, to, action }]. `to` is where the teacher can fix it. isExtra is for Show more. */
export function findAttention(data, classInfo) {
  const { attention, categories, learning_outcomes } = data;
  const to = (tab) => classUrl(classInfo, tab);
  const items = [];
  const hasStarted = isStarted(data); // before that, the setup steps say the rest
  const add = (key, title, text, address, action) => items.push({ key, title, text, to: address, action });

  if (hasStarted) {
    // One more line takes the same room as the button
    const shown = attention.missing.length > MISSING + 1 ? MISSING : attention.missing.length;
    attention.missing.forEach(({ id, title, students }, index) => {
      add(`missing-${id}`, title, students === data.students ? "Nobody has a score yet" : `${count(students, "score")} missing`, to(`grades?${new URLSearchParams({ assessment: title })}`), "Enter scores");
      items.at(-1).isExtra = index >= shown;
    });
  }
  const { limit, students: absent } = attention.absences;
  if (absent.length > 0) {
    add("absences", `${count(absent.length, "student")} near, at or over the absence limit`, inShort(absent.map((student) => `${student.name} (${warningText(student, limit)})`), 2), to("attendance?view=results"), "Open attendance");
  }
  const total = totalWeight(categories);
  if (total !== 100) add("weights", `Weights add up to ${total}%, not 100%`, `Final percentages are too ${total < 100 ? "low" : "high"} until this is fixed.`, to("categories"), "Edit categories");
  const high = attention.high_scores;
  if (high.length > 0) {
    const [{ enrollment_id: student, title }] = high;
    add("high", `${count(high.length, "score is", "scores are")} above the highest score`, inShort(high.map((item) => `${item.name}, ${item.title}: ${item.score} out of ${item.max_score}`), 2),
      to(`grades?${new URLSearchParams({ student, assessment: title })}`), "Correct");
  }
  if (attention.old_zeros > 0) {
    const isOne = attention.old_zeros === 1;
    add("zeros", `${count(attention.old_zeros, "old zero", "old zeros")} to review`, `${isOne ? "It" : "They"} may be ${isOne ? "a missing score" : "missing scores"}, and ${isOne ? "counts" : "count"} as 0 for now.`, to("grades?review=zeros"), "Review");
  }
  if (!hasStarted) return items;

  const unlinked = learning_outcomes.filter(({ assessments }) => assessments === 0);
  if (unlinked.length > 0) {
    add("outcomes", `${inShort(unlinked.map(({ code }) => `LO${code}`), 6)} ${unlinked.length === 1 ? "has" : "have"} no assessment that counts`, "Choose it in an assessment to see its result.", to("classwork"), "Open classwork");
  }
  if (learning_outcomes.length === 0) add("no-outcomes", "This class has no learning outcomes yet", "Scores and grades still work.", to("edit"), "Add outcomes");
  return items;
}

/** Why some students are INC, in one sentence, or null. */
export function whyIncomplete({ results, waiting, upcoming, categories, attention }) {
  if (results.incomplete === 0) return null;
  const forAttendance = categories.find(({ is_attendance }) => is_attendance)?.name;
  const empty = waiting.filter((name) => name !== forAttendance);
  const reasons = [
    ...(attention.missing.length > 0 ? ["scores are missing"] : []),
    ...(upcoming > 0 ? [`${count(upcoming, "assessment is", "assessments are")} still ahead`] : []),
    ...(empty.length > 0 ? [`${inShort(empty)} ${empty.length === 1 ? "has" : "have"} no work that counts yet`] : []),
    ...(waiting.includes(forAttendance) ? ["some attendance is not marked"] : []),
  ];
  return `${count(results.incomplete, "student is", "students are")} ${INCOMPLETE}, because ${inShort(reasons, 4)}. Their grades so far are in these numbers too.`;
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
