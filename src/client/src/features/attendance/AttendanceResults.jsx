import { memo, useSyncExternalStore } from "react";
import { Link } from "react-router-dom";
import Notice from "../../components/ui/Notice";
import { cn } from "../../lib/cn";
import { count } from "../../lib/count";
import { shortDate } from "../../lib/dates";
import { isBefore, JOINED_LATER, NOT_MARKED, sessionName, shortDay, STATUSES, statusOf, warningText } from "./attendance";

const cell = "tabular border-b border-line px-2.5 py-2.5 text-center whitespace-nowrap";
const nameCell = "sticky left-0 z-[1] w-36 min-w-36 border-r border-b border-line border-r-line-strong/50 px-3 py-2.5 text-left sm:w-60 sm:min-w-60 sm:px-5";
const TOTALS = [...STATUSES.map(({ value, label }) => ({ value, label })), { value: "unmarked", label: NOT_MARKED }];

const StudentRow = memo(function StudentRow({ book, student, sessions, limit }) {
  const totals = useSyncExternalStore(book.subscribe, () => book.getStudent(student.enrollment_id));
  const warning = warningText(totals, limit);
  return (
    <tr>
      <th scope="row" className={cn(nameCell, "bg-sheet font-semibold")}>
        <span className="block leading-tight wrap-anywhere">{student.last_name}, {student.first_name}</span>
        <span className="tabular block text-sm font-normal text-ink-soft">{student.student_number}</span>
        {student.joined_on && <span className="block text-sm font-normal text-ink-soft">Joined {shortDate(student.joined_on)}</span>}
        {warning && <span className="block text-sm font-semibold text-warn">{warning}</span>}
      </th>
      <td className={cn(cell, "text-lg font-bold")}>{totals.rate === null ? "–" : `${totals.rate}%`}</td>
      {TOTALS.map(({ value }) => <td key={value} className={cn(cell, value === "unmarked" && "border-r border-r-line-strong/50")}>{totals[value]}</td>)}
      {sessions.map((session) => {
        const status = statusOf(totals.marks[session.id]);
        const note = totals.notes[session.id];
        const empty = isBefore(session, student) ? JOINED_LATER : NOT_MARKED;
        return (
          <td key={session.id} className={cn(cell, "px-1")} title={note}>
            <abbr title={status?.label ?? empty} className={cn("mx-auto grid size-8 place-items-center rounded-lg font-semibold no-underline", status ? status.tint : "text-ink-soft")}>
              <span>{status?.key ?? (empty === NOT_MARKED ? "–" : <span className="sr-only">{empty}</span>)}{note && <span aria-label=", has a note" role="img">*</span>}</span>
            </abbr>
          </td>
        );
      })}
    </tr>
  );
});

/** Totals and the rate of every student, and every class day in a column. */
export default function AttendanceResults({ book, sessions, students, settings, peopleUrl, onSession }) {
  const text = useSyncExternalStore(book.subscribe, () =>
    students.map(({ enrollment_id }) => book.getStudent(enrollment_id)).filter(({ warning }) => warning)
      .map((student) => `${student.first_name} ${student.last_name}: ${warningText(student, settings.absence_limit)}`).join("\n"));
  const warned = text ? text.split("\n") : [];
  const headerCell = "sticky top-0 z-[2] border-b border-line bg-ground px-2.5 py-3 align-bottom text-sm font-bold";
  return (
    <>
      {warned.length > 0 && (
        <Notice title={`${count(warned.length, "student")} near or over the absence limit.`} list={[...warned.slice(0, 5), ...(warned.length > 5 ? [`and ${warned.length - 5} more`] : [])]}>
          This never changes a grade.
        </Notice>
      )}
      <div tabIndex={0} role="region" aria-label="Attendance of every student" className="relative mt-5 max-h-[calc(100dvh-9rem)] overflow-auto overscroll-x-contain border-y border-line max-sm:-mx-(--edge) sm:rounded-2xl sm:border-x">
        <table className="w-full border-separate border-spacing-0">
          <caption className="sr-only">Attendance per student and class day</caption>
          <thead>
            <tr>
              <th scope="col" className={cn(nameCell, "top-0 z-[3] bg-ground align-bottom font-bold")}>Student</th>
              <th scope="col" className={headerCell}>Rate</th>
              {TOTALS.map(({ value, label }) => <th key={value} scope="col" className={cn(headerCell, value === "unmarked" && "border-r border-r-line-strong/50")}>{label}</th>)}
              {sessions.map((session) => (
                <th key={session.id} scope="col" className={cn(headerCell, "px-1")}>
                  <button type="button" onClick={() => onSession(session.id)} aria-label={`Open ${sessionName(session)}`} className="min-h-11 rounded-lg px-1.5 font-bold underline underline-offset-4 hover:bg-hover">
                    <span className="block whitespace-nowrap">{shortDay(session)}</span>
                    {session.label && <span className="block max-w-16 truncate font-normal">{session.label}</span>}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {students.map((student) => <StudentRow key={student.enrollment_id} book={book} student={student} sessions={sessions} limit={settings.absence_limit} />)}
          </tbody>
        </table>
      </div>
      <div className="mt-4 max-w-prose space-y-2 text-ink-soft">
        <p>{STATUSES.map(({ key, label }) => `${key} is ${label}`).join(", ")}. A dash is not marked yet, an empty cell is from before the student joined, and * has a note.</p>
        <p>The rate counts Present as 100%, Late as {settings.late_percent}% and Absent as 0%. Excused and not marked are left out.</p>
        <p>If a student joined the class late, set the date in <Link to={peopleUrl} className="font-semibold underline underline-offset-4">People</Link>.</p>
      </div>
    </>
  );
}
