import { useCallback, useRef, useState } from "react";
import { STATUSES } from "./attendance";
import StudentMark from "./StudentMark";

const COLUMNS = STATUSES.length + 1; // the last one is the note
const KEYS = Object.fromEntries(STATUSES.map(({ key, value }) => [key.toLowerCase(), value]));

/**
 * Every student with the four choices. For the keyboard it is one stop: arrow keys move, and P, L, A and E
 * mark the student and go to the next one. So a class takes one key per student.
 */
export default function MarkingList({ book, session, students, limit, onNote }) {
  const listRef = useRef(null);
  const [active, setActive] = useState({ row: 0, col: 0 });
  const current = useRef(students);
  current.current = students;
  const row = Math.min(active.row, students.length - 1);

  const setStatus = useCallback((at, status) => book.set(session.id, [{ studentId: current.current[at].enrollment_id, status }]), [book, session.id]);
  const goTo = (nextRow, col) => {
    const at = Math.max(0, Math.min(students.length - 1, nextRow));
    setActive({ row: at, col });
    const button = listRef.current.querySelector(`[data-row="${at}"] [data-col="${col}"]`);
    button.focus({ preventScroll: true });
    // The header of the page and the bar with the totals must not cover it
    button.closest("li").scrollIntoView({ block: "nearest" });
  };

  const onKeyDown = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const at = Number(e.target.closest("[data-row]").dataset.row);
    const col = Number(e.target.dataset.col);
    const moves = {
      ArrowDown: () => goTo(at + 1, col), ArrowUp: () => goTo(at - 1, col),
      ArrowRight: () => goTo(at, Math.min(COLUMNS - 1, col + 1)), ArrowLeft: () => goTo(at, Math.max(0, col - 1)),
      Home: () => goTo(0, col), End: () => goTo(students.length - 1, col),
      Delete: () => setStatus(at, null), Backspace: () => setStatus(at, null),
    };
    const status = KEYS[e.key.toLowerCase()];
    if (!moves[e.key] && !status) return;
    e.preventDefault();
    if (moves[e.key]) {
      moves[e.key]();
      return;
    }
    setStatus(at, status);
    goTo(at + 1, STATUSES.findIndex(({ value }) => value === status));
  };
  const onFocus = (e) => {
    if (e.target.dataset.col === undefined) return;
    const next = { row: Number(e.target.closest("[data-row]").dataset.row), col: Number(e.target.dataset.col) };
    setActive((now) => (now.row === next.row && now.col === next.col ? now : next));
  };

  return (
    <ul ref={listRef} aria-label="Students" onKeyDown={onKeyDown} onFocus={onFocus} className="max-w-[52rem] divide-y divide-line [&>li]:scroll-mt-52 [&>li]:scroll-mb-6">
      {students.map((student, index) => (
        <StudentMark
          key={student.enrollment_id}
          book={book}
          session={session}
          student={student}
          row={index}
          activeCol={index === row ? active.col : -1}
          limit={limit}
          onStatus={setStatus}
          onNote={onNote}
        />
      ))}
    </ul>
  );
}
