import { CheckCheck, ChevronLeft, ChevronRight, EllipsisVertical, Pencil, SearchX, Trash2 } from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { toast } from "sonner";
import Button, { IconButton } from "../../components/ui/Button";
import Menu from "../../components/ui/Menu";
import SaveStatus from "../../components/ui/SaveStatus";
import SearchField from "../../components/ui/SearchField";
import Select from "../../components/ui/Select";
import { EmptyState } from "../../components/ui/States";
import { Centered } from "../../components/ui/TabPage";
import { cn } from "../../lib/cn";
import { count } from "../../lib/count";
import { matchesStudent } from "../../lib/students";
import { useUndo } from "../../lib/useUndo";
import { forAllPresent, isBefore, JOINED_LATER, NOT_MARKED, sessionName, STATUSES } from "./attendance";
import MarkingList from "./MarkingList";
import NoteDialog from "./NoteDialog";

/** How many students have each status on this day, with what is on the screen now. */
function DayTotals({ book, session, students }) {
  const text = useSyncExternalStore(book.subscribe, () => {
    const marks = students.map((student) => book.getMark(session.id, student.enrollment_id).status ?? (isBefore(session, student) ? JOINED_LATER : NOT_MARKED));
    const countOf = (mark) => marks.filter((item) => item === mark).length;
    const later = countOf(JOINED_LATER);
    return [...STATUSES.map(({ value, label }) => `${label} ${countOf(value)}`), `${NOT_MARKED} ${countOf(NOT_MARKED)}`, ...(later > 0 ? [`${JOINED_LATER} ${later}`] : [])].join("|");
  });
  return (
    <ul aria-label="Totals of this day" className="tabular flex flex-wrap gap-x-4 gap-y-0.5 text-sm sm:text-base">
      {text.split("|").map((item) => {
        const at = item.lastIndexOf(" ");
        const [label, number] = [item.slice(0, at), item.slice(at + 1)];
        const isWaiting = label === NOT_MARKED && number !== "0";
        return <li key={label} className={cn(isWaiting && "font-semibold text-warn")}>{label} <strong className="font-semibold">{number}</strong></li>;
      })}
    </ul>
  );
}

/** Marks one class day. The totals and the save status stay on the screen while scrolling. */
export default function TakeAttendance({ book, sessions, session, students, limit, onSession, onEdit, onDelete }) {
  const [search, setSearch] = useState("");
  const [noteFor, setNoteFor] = useState(null);
  const at = sessions.indexOf(session);
  const shown = students.filter((student) => matchesStudent(student, search));

  const showUndo = useUndo(book, session.id);
  const markAll = () => {
    const { marked, skipped } = forAllPresent(session, students, ({ enrollment_id }) => book.getMark(session.id, enrollment_id).status);
    const later = skipped.length > 0 ? ` ${count(skipped.length, "student")} joined later and ${skipped.length === 1 ? "is" : "are"} not marked.` : "";
    if (marked.length === 0) {
      toast(`Everybody is marked already.${later}`);
      return;
    }
    const undo = book.set(session.id, marked.map(({ enrollment_id }) => ({ studentId: enrollment_id, status: "present" })));
    showUndo(`Marked ${count(marked.length, "student")} present.${later}`, undo);
  };
  const saveNote = (change) => {
    book.set(session.id, [{ studentId: noteFor.enrollment_id, ...change }]);
    setNoteFor(null);
  };

  return (
    <Centered>
      {/* One row if there is room. The day is on the left, and what to do with it on the right */}
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-4">
        <div className="flex min-w-0 items-center max-sm:w-full sm:gap-1">
          <Select
            aria-label="Class day"
            className="h-11 min-w-0 flex-1 rounded-full border-line-strong font-semibold sm:w-64"
            value={String(session.id)}
            onChange={(value) => onSession(Number(value))}
            options={[...sessions].reverse().map((item) => ({ value: String(item.id), label: sessionName(item) }))}
          />
          <IconButton icon={ChevronLeft} label="Class day before" aria-disabled={at === 0} className="aria-disabled:opacity-40" onClick={() => at > 0 && onSession(sessions[at - 1].id)} />
          <IconButton icon={ChevronRight} label="Next class day" aria-disabled={at === sessions.length - 1} className="aria-disabled:opacity-40" onClick={() => at < sessions.length - 1 && onSession(sessions[at + 1].id)} />
          <Menu
            trigger={<IconButton icon={EllipsisVertical} label="Options for this class day" className="-mr-2" />}
            items={[{ label: "Edit date or label", icon: Pencil, onSelect: onEdit }, { label: "Delete class day", icon: Trash2, onSelect: onDelete, danger: true }]}
          />
        </div>
        <div className="flex gap-3 max-sm:w-full max-sm:flex-col">
          <SearchField label="Search students" value={search} onChange={setSearch} className="sm:w-64" />
          <Button variant="primary" icon={CheckCheck} onClick={markAll}>Mark all present</Button>
        </div>
      </div>

      {/* Below the header on phones, and below the tabs */}
      <div className="sticky top-30 z-10 -mx-(--edge) mt-4 flex items-center justify-between gap-4 border-b border-line bg-sheet px-(--edge) py-2 lg:top-14">
        <DayTotals book={book} session={session} students={students} />
        <SaveStatus book={book} noun="mark" />
      </div>
      <p className="mt-3 hidden text-sm text-ink-soft lg:block">With the keyboard: P, L, A or E marks a student and goes to the next one. The arrow keys move, and Delete removes a mark.</p>

      {shown.length === 0
        ? <EmptyState icon={SearchX} title="No matches" text={`No student in this class matches “${search}”.`} />
        : <MarkingList key={session.id} book={book} session={session} students={shown} limit={limit} onNote={setNoteFor} />}
      {noteFor && (
        <NoteDialog
          student={noteFor}
          mark={book.getMark(session.id, noteFor.enrollment_id)}
          onSave={(note) => saveNote({ note })}
          onClear={() => saveNote({ status: null })}
          onClose={() => setNoteFor(null)}
        />
      )}
    </Centered>
  );
}
