import { ClipboardList, FileText, FolderKanban, Presentation, Shapes, SquarePen, Timer } from "lucide-react";

/** Assessment types in the order they are shown. */
export const TYPES = [
  { name: "Exam", plural: "Exams", icon: FileText },
  { name: "Long Quiz", plural: "Long quizzes", icon: ClipboardList },
  { name: "Short Quiz", plural: "Short quizzes", icon: Timer },
  { name: "Assignment", plural: "Assignments", icon: SquarePen },
  { name: "Project", plural: "Projects", icon: FolderKanban },
  { name: "Presentation", plural: "Presentations", icon: Presentation },
  { name: "Others", plural: "Others", icon: Shapes },
];

const OTHERS = TYPES.at(-1);

/** Group by type for display. Within a type, the oldest assessment comes first. */
export function groupByType(assessments) {
  return TYPES.map((type) => ({
    ...type,
    items: assessments
      .filter((item) => (TYPES.find(({ name }) => name === item.type) ?? OTHERS) === type)
      .sort((a, b) => a.date_taken.localeCompare(b.date_taken) || a.title.localeCompare(b.title)),
  })).filter(({ items }) => items.length > 0);
}

export const percent = (fraction) => `${Math.round(fraction * 1000) / 10}%`;

/** Total weight as a percentage, without rounding noise such as 99.99999. */
export const totalWeight = (assessments) =>
  Math.round(assessments.reduce((sum, { weight }) => sum + weight, 0) * 1000) / 10;

export const longDate = (isoDate) =>
  new Date(`${isoDate}T00:00`).toLocaleDateString("en-PH", { month: "long", day: "numeric", year: "numeric" });
