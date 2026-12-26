import { ClipboardList, FileText, FolderKanban, Presentation, Shapes, SquarePen, Timer } from "lucide-react";

const ICONS = {
  Exam: FileText,
  "Long Quiz": ClipboardList,
  "Short Quiz": Timer,
  Assignment: SquarePen,
  Project: FolderKanban,
  Presentation,
};

/** The icon of an assessment type. Decorative. */
export default function TypeIcon({ type, size = 24 }) {
  const Icon = ICONS[type] ?? Shapes;
  return <Icon size={size} aria-hidden="true" />;
}
