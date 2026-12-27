/** Assessment types in the order they are shown. */
export const TYPES = [
  { name: "Exam", plural: "Exams" },
  { name: "Long Quiz", plural: "Long quizzes" },
  { name: "Short Quiz", plural: "Short quizzes" },
  { name: "Assignment", plural: "Assignments" },
  { name: "Project", plural: "Projects" },
  { name: "Presentation", plural: "Presentations" },
  { name: "Others", plural: "Others" },
];

const OTHERS = TYPES.at(-1);

/** Group by type, to count them. */
export function groupByType(assessments) {
  return TYPES.map((type) => ({
    ...type,
    items: assessments
      .filter((item) => (TYPES.find(({ name }) => name === item.type) ?? OTHERS) === type),
  })).filter(({ items }) => items.length > 0);
}

export const percent = (fraction) => `${Math.round(fraction * 1000) / 10}%`;

/** The weights of categories as a percentage, without rounding noise such as 99.99999. */
export const totalWeight = (categories) => Math.round(categories.reduce((sum, { weight }) => sum + weight, 0) * 10000) / 100;

/** How the assessments of a category count together. */
export const COUNTING = [
  { value: "points", label: "By points", text: "All points earned, divided by all points possible. Longer work counts more." },
  { value: "equal", label: "Equally", text: "The average of the percentages. Every assessment counts the same." },
];
export const countingName = ({ counting, is_attendance }) => (is_attendance ? "From attendance" : COUNTING.find(({ value }) => value === counting).label);

/** The categories that an assessment can be in. The one of attendance has none. */
export const forAssessments = (categories) => categories.filter(({ is_attendance }) => !is_attendance);

const byDate = (a, b) => a.date_given.localeCompare(b.date_given) || a.title.localeCompare(b.title);

/** The assessments per category, as [{ category, items }]. A category without any is left out unless showsEmpty. */
export function groupByCategory({ categories, assessments }, { showsEmpty = false } = {}) {
  return categories
    .map((category) => ({ category, items: assessments.filter(({ category_id }) => category_id === category.id).sort(byDate) }))
    .filter(({ items }) => showsEmpty || items.length > 0);
}

/** How much of the final grade an assessment is: "25%", "about 8%" or "Not counted". Tiny shares get a decimal. */
export function shareText({ is_counted, share }) {
  if (!is_counted) return "Not counted";
  if (Math.abs(share * 1000 - Math.round(share * 1000)) < 1e-6 && share >= 0.001) return percent(share);
  return `about ${share >= 0.01 ? `${Math.round(share * 100)}%` : percent(share)}`;
}

/** The exams that count in a list of assessments. Two or more in one category may need different weights. */
export const examsIn = (items) => items.filter(({ type, is_counted }) => type === "Exam" && is_counted);
