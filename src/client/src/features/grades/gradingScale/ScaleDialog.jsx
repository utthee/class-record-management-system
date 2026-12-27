import { ArrowRight } from "lucide-react";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import { finalGrade } from "../../../lib/labels";
import { count } from "../../../lib/programOutcomes";

/** Shows every grade that changes, before the scale is saved. `plan` is the preview of Flask. */
export default function ScaleDialog({ plan, onConfirm, onClose }) {
  const { changes, graded_count, is_default } = plan;
  const total = changes.length;
  const who = total > 0
    ? `${total} of ${count(graded_count, "graded student")} ${total === 1 ? "gets" : "get"} another grade`
    : graded_count === 1 ? "The only graded student keeps their grade" : `All ${graded_count} graded students keep their grade`;
  return (
    <ConfirmDialog
      title={total === 0 ? `No ${finalGrade} changes` : `Change ${count(total, finalGrade)}?`}
      description={
        graded_count === 0 ? "Nobody in this class has a grade yet." : `${who}. Scores and percentages stay the same.`
      }
      confirmLabel={is_default ? "Use school default" : "Save scale"}
      workingLabel="Saving…"
      onConfirm={onConfirm}
      onClose={onClose}
    >
      {total > 0 && (
        <ul className="mt-4 divide-y divide-line border-y border-line">
          {changes.map((change) => (
            <li key={change.student_number} className="flex items-center gap-4 py-2.5">
              <span className="min-w-0 flex-1">
                <span className="block font-semibold break-words">{change.last_name}, {change.first_name}</span>
                <span className="tabular block text-sm text-ink-soft">{change.student_number}, {change.percentage}%</span>
              </span>
              <span className="tabular flex shrink-0 items-center gap-2 text-lg">
                {change.old}
                <ArrowRight size={18} role="img" aria-label="changes to" className="text-ink-soft" />
                <strong className="font-bold">{change.new}</strong>
              </span>
            </li>
          ))}
        </ul>
      )}
    </ConfirmDialog>
  );
}
