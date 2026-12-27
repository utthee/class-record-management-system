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

/** Group by type for display. Within a type, the oldest assessment comes first. */
export function groupByType(assessments) {
  return TYPES.map((type) => ({
    ...type,
    items: assessments
      .filter((item) => (TYPES.find(({ name }) => name === item.type) ?? OTHERS) === type)
      .sort((a, b) => a.date_given.localeCompare(b.date_given) || a.title.localeCompare(b.title)),
  })).filter(({ items }) => items.length > 0);
}

export const percent = (fraction) => `${Math.round(fraction * 1000) / 10}%`;

/** Total weight as a percentage, without rounding noise such as 99.99999. */
export const totalWeight = (assessments) =>
  Math.round(assessments.reduce((sum, { weight }) => sum + weight, 0) * 1000) / 10;

export const longDate = (isoDate) =>
  new Date(`${isoDate}T00:00`).toLocaleDateString("en-PH", { month: "long", day: "numeric", year: "numeric" });
