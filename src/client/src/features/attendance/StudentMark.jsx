import { NotebookPen, TriangleAlert } from "lucide-react";
import { memo, useSyncExternalStore } from "react";
import { cn } from "../../lib/cn";
import { shortDate } from "../../lib/dates";
import { isBefore, JOINED_LATER, NOT_MARKED, STATUSES, warningText } from "./attendance";

/** One student on one class day. Only the button with `activeCol` can be reached with Tab, see MarkingList. */
function StudentMark({ book, session, student, row, activeCol, limit, onStatus, onNote }) {
  const mark = useSyncExternalStore(book.subscribe, () => book.getMark(session.id, student.enrollment_id));
  const totals = useSyncExternalStore(book.subscribe, () => book.getStudent(student.enrollment_id));
  const name = `${student.first_name} ${student.last_name}`;
  const joinedLater = isBefore(session, student);
  const warning = warningText(totals, limit);
  return (
    <li>
      <div role="group" aria-label={name} data-row={row} className="py-3 md:grid md:grid-cols-[minmax(0,1fr)_auto] md:items-center md:gap-5">
        <div className="flex min-w-0 items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="leading-snug font-semibold wrap-anywhere md:text-lg">{student.last_name}, {student.first_name}</p>
            <p className="tabular text-sm text-ink-soft">
              {student.student_number}{joinedLater && `, joined ${shortDate(student.joined_on)}`}
            </p>
            {warning && <p className="flex items-center gap-1.5 text-sm font-semibold text-warn"><TriangleAlert size={16} aria-hidden="true" className="shrink-0" />{warning}</p>}
            {mark.note && <p className="text-sm wrap-anywhere text-ink-soft">Note: {mark.note}</p>}
          </div>
          {mark.state === "failed" && <span className="shrink-0 rounded-full bg-bad-tint px-3 py-1 text-sm font-semibold text-bad">Not saved</span>}
          {mark.state !== "failed" && !mark.status && (
            <span className="shrink-0 rounded-full border border-dashed border-line-strong px-3 py-0.5 text-sm font-semibold text-ink-soft">{joinedLater ? JOINED_LATER : NOT_MARKED}</span>
          )}
        </div>
        <div className="mt-2 flex items-center gap-1.5 md:mt-0">
          {STATUSES.map(({ value, label, chosen }, col) => {
            const isChosen = mark.status === value;
            return (
              <button
                key={value}
                type="button"
                data-col={col}
                tabIndex={activeCol === col ? 0 : -1}
                aria-pressed={isChosen}
                onClick={() => onStatus(row, value)}
                className={cn(
                  "min-h-11 min-w-0 flex-1 rounded-xl border px-1 text-sm font-semibold sm:text-base md:w-24 md:flex-none",
                  isChosen ? cn("border-transparent", chosen) : "border-line-strong bg-sheet hover:bg-hover",
                )}
              >
                {label}
              </button>
            );
          })}
          <button
            type="button"
            data-col={STATUSES.length}
            tabIndex={activeCol === STATUSES.length ? 0 : -1}
            aria-label={mark.note ? "Change the note" : "Add a note"}
            title={mark.note ? "Change the note" : "Add a note"}
            onClick={() => onNote(student)}
            className={cn("grid size-11 shrink-0 place-items-center rounded-xl hover:bg-hover", mark.note ? "text-maroon" : "text-ink-soft")}
          >
            <NotebookPen size={20} aria-hidden="true" />
          </button>
        </div>
      </div>
    </li>
  );
}

export default memo(StudentMark);
