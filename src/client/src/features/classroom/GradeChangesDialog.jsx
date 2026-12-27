import { ArrowRight } from "lucide-react";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { gradeText } from "../../lib/categories";
import { count } from "../../lib/programOutcomes";

/** Shows every grade that changes, before a category change is saved. `plan` is what Flask found. */
export default function GradeChangesDialog({ plan, onConfirm, onClose }) {
  const { changes, graded_count } = plan;
  const total = changes.length;
  return (
    <ConfirmDialog
      title={total === 0 ? "No grade changes" : `Change the ${total === 1 ? "grade" : "grades"} of ${count(total, "student")}?`}
      description={
        graded_count === 0 && total === 0 ? "Nobody in this class has a grade yet."
          : total === 0 ? "Every student keeps the same grade."
            : "These are the old and new grades. Scores stay the same."
      }
      confirmLabel="Save changes"
      workingLabel="Saving…"
      onConfirm={onConfirm}
      onClose={onClose}
    >
      {total > 0 && (
        <ul tabIndex={0} aria-label="Old and new grades" className="mt-4 divide-y divide-line border-y border-line">
          {changes.map((change) => (
            <li key={change.student_number} className="py-2.5">
              <span className="block font-semibold wrap-anywhere">{change.last_name}, {change.first_name}</span>
              <span className="tabular flex flex-wrap items-center gap-x-2">
                <span className="text-ink-soft">{gradeText(change.old)}</span>
                <ArrowRight size={18} role="img" aria-label="changes to" className="shrink-0 text-ink-soft" />
                <strong className="font-semibold">{gradeText(change.new)}</strong>
              </span>
            </li>
          ))}
        </ul>
      )}
    </ConfirmDialog>
  );
}
