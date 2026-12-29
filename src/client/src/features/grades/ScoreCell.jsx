import { Check, CircleQuestionMark, LoaderCircle, TriangleAlert } from "lucide-react";
import { memo, useLayoutEffect, useRef, useSyncExternalStore } from "react";
import { cn } from "../../lib/cn";
import { parseScore } from "./parseScore";

const STATUS_ICONS = {
  waiting: { icon: LoaderCircle, className: "animate-spin text-ink-soft" },
  saving: { icon: LoaderCircle, className: "animate-spin text-ink-soft" },
  saved: { icon: Check, className: "text-good" },
  failed: { icon: TriangleAlert, className: "text-bad" },
  invalid: { icon: TriangleAlert, className: "text-bad" },
  check: { icon: TriangleAlert, className: "text-warn" },
};
const STATUS_LABELS = { waiting: "saving", saving: "saving", saved: "saved", failed: "not saved", invalid: "needs fixing", check: "please check" };

/**
 * One score. `mode` is only set on the active cell: "select" (moving around),
 * "edit" (typing replaces, arrows move) or "caret" (arrows move in the text). "start" is the cell that Tab
 * goes to while nobody used the table yet. It looks like the others.
 */
function ScoreCell({ book, student, column, row, col, mode, draft, isInRange, hasHandle, showsAbove, isGroupEnd, onDraft }) {
  const cell = useSyncExternalStore(book.subscribe, () => book.getCell(student.student_number, column.title));
  const cellRef = useRef(null);
  const inputRef = useRef(null);
  const isActive = Boolean(mode) && mode !== "start";
  const isEditing = mode === "edit" || mode === "caret";

  // Runs before the browser paints, so the phone keyboard opens on the same tap
  useLayoutEffect(() => {
    if (!isActive) return;
    if (isEditing) {
      if (document.activeElement !== inputRef.current) {
        inputRef.current.focus({ preventScroll: true });
        if (mode === "edit") inputRef.current.select();
      }
    } else if (cellRef.current.closest("table").dataset.focused) {
      cellRef.current.focus({ preventScroll: true });
    }
    if (cellRef.current.closest("table").dataset.focused) {
      cellRef.current.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }, [isActive, isEditing, mode]);

  const draftError = isEditing ? parseScore(draft, column.max_score).error : null;
  const status = isEditing ? (draftError ? "invalid" : "idle") : cell.status;
  // While typing, the message is about what is typed, unless nothing changed yet
  const message = draftError || (!isEditing || draft === cell.text ? cell.message : "");
  const isBad = status === "invalid" || status === "failed";
  const StatusIcon = STATUS_ICONS[status]?.icon;
  const label = `${student.first_name} ${student.last_name}, ${column.title}`;

  return (
    <td
      ref={cellRef}
      role="gridcell"
      data-row={row}
      data-col={col}
      tabIndex={mode && !isEditing ? 0 : -1}
      aria-selected={isActive || isInRange}
      aria-invalid={isBad || undefined}
      aria-label={isEditing ? undefined : `${label}: ${cell.text || "not scored"}${cell.isOldZero ? ", old zero to review" : ""}${STATUS_LABELS[status] ? `, ${STATUS_LABELS[status]}. ${message}` : ""}`}
      className={cn(
        "relative h-13 scroll-mt-28 scroll-ml-34 border-b border-line p-0 outline-none select-none sm:scroll-ml-60 lg:scroll-mr-54 lg:scroll-ml-52 min-[1600px]:scroll-ml-72",
        isGroupEnd ? "border-r border-r-line-strong/50" : "border-r",
        isBad ? "bg-bad-tint" : status === "check" ? "bg-warn-tint" : isInRange ? "bg-maroon-tint" : "bg-sheet",
        isActive && "z-[1] ring-2 ring-inset",
        isActive && (isBad ? "ring-bad" : "ring-focus"),
      )}
    >
      {isEditing ? (
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => onDraft(e.target.value)}
          inputMode="decimal"
          autoComplete="off"
          enterKeyHint="next"
          aria-label={`${label}, out of ${column.max_score}`}
          aria-invalid={Boolean(draftError)}
          aria-describedby={message ? "score-message" : undefined}
          className={cn("tabular h-full w-full bg-transparent px-4 text-right text-lg font-semibold shadow-none outline-none select-text", draftError && "text-bad")}
        />
      ) : (
        <span
          className={cn(
            "tabular flex h-full items-center justify-end px-4 text-lg",
            isBad ? "font-semibold text-bad" : cell.text === "" ? "text-ink-soft" : "font-medium",
            cell.isOldZero && "text-warn",
          )}
        >
          {StatusIcon && <StatusIcon size={16} aria-hidden="true" className={cn("absolute left-2", STATUS_ICONS[status].className)} />}
          {cell.isOldZero && <CircleQuestionMark size={16} aria-hidden="true" className="absolute left-2 text-warn" />}
          {cell.text || "–"}
        </span>
      )}
      {isActive && message && (
        <span
          id="score-message"
          role="alert"
          className={cn("absolute z-10 w-max max-w-56 rounded-xl bg-bad px-3 py-2 text-left text-sm font-semibold text-white shadow-lg", col < 2 ? "left-0" : "right-0", showsAbove ? "bottom-full mb-1.5" : "top-full mt-1.5")}
        >
          {message}
        </span>
      )}
      {hasHandle && (
        <span data-fill-handle aria-hidden="true" title="Drag down to fill" className="absolute -right-1 -bottom-1 z-10 hidden size-3 cursor-crosshair rounded-xs border-2 border-white bg-focus pointer-fine:block" />
      )}
    </td>
  );
}

export default memo(ScoreCell);
