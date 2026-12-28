import { Mail } from "lucide-react";
import { memo, useSyncExternalStore } from "react";
import Avatar from "../../components/ui/Avatar";
import { IconButton } from "../../components/ui/Button";
import FullText from "../../components/ui/FullText";
import { percent, shareText } from "../../lib/assessments";
import { cn } from "../../lib/cn";
import { FINAL_GRADE, finalGrade, GRADE_SO_FAR, soFar } from "../../lib/labels";
import { rateText } from "../attendance/attendance";
import ScoreCell from "./ScoreCell";
import { rangeOf } from "./useGridSelection";

function Totals({ book, studentId, hasAttendance }) {
  const { percentage, final_grade: grade, grade_so_far, isIncomplete, isPending, attendance } = useSyncExternalStore(book.subscribe, () => book.getRow(studentId));
  const label = percentage === null ? "No percentage yet" : `Percentage ${isIncomplete ? soFar(percentage) : percentage}`;
  const gradeLabel = grade === null ? `No ${finalGrade} yet` : `${FINAL_GRADE} ${grade}${grade_so_far ? `, ${GRADE_SO_FAR.toLowerCase()} ${grade_so_far}` : ""}`;
  const note = "block text-xs font-semibold whitespace-nowrap text-warn";
  const style = "tabular border-b border-line bg-ground px-3 text-right text-lg lg:sticky";
  return (
    <>
      {hasAttendance && (
        <td role="gridcell" aria-label={`Attendance ${rateText(attendance)}`} className="tabular border-r border-b border-line border-r-line-strong/50 bg-ground px-2.5 text-right">
          {attendance.is_marked ? rateText(attendance) : "–"}
        </td>
      )}
      <td role="gridcell" aria-label={`${label}${isPending ? ", not final" : ""}`} className={cn(style, "font-bold lg:right-25 lg:border-l", isPending && "text-ink-soft")}>
        <span className="block leading-tight">{percentage === null ? "–" : `${percentage}%`}</span>
        {isIncomplete && percentage !== null && <span className={note}>so far</span>}
      </td>
      <td role="gridcell" aria-label={gradeLabel} className={cn(style, "font-semibold lg:right-0", isPending && "text-ink-soft")}>
        <span className="block leading-tight">{grade ?? "–"}</span>
        {grade_so_far && <span className={note}>{soFar(grade_so_far)}</span>}
      </td>
    </>
  );
}

/** Only gets new props when something in this row changes, so other rows are left alone. */
const StudentRow = memo(function StudentRow({ book, student, row, columns, activeCol, mode, draft, left, right, handleCol, showsAbove, hasAttendance, onDraft, onEmail }) {
  return (
    <tr>
      <th scope="row" className="sticky left-0 z-[2] border-r border-b border-line border-r-line-strong/50 bg-sheet px-3 text-left font-normal sm:px-5">
        {/* A very long name must not push the scores away. The whole name is in the title */}
        <span className="flex items-center gap-3">
          <Avatar firstName={student.first_name} lastName={student.last_name} className="hidden size-10 text-sm sm:grid" />
          <span className="min-w-0 flex-1 leading-tight">
            <span title={`${student.last_name}, ${student.first_name}`} className="line-clamp-2 font-semibold wrap-anywhere sm:block sm:max-w-52 sm:truncate">{student.last_name}, {student.first_name}</span>
            <span className="tabular hidden text-sm text-ink-soft sm:block">{student.student_number}</span>
          </span>
          <IconButton icon={Mail} label={`Email grades to ${student.first_name} ${student.last_name}`} onClick={() => onEmail(student)} className="-mr-2 hidden text-ink-soft lg:grid" />
        </span>
      </th>
      {columns.map((column, col) => (
        <ScoreCell
          key={column.title}
          book={book}
          student={student}
          column={column}
          row={row}
          col={col}
          mode={activeCol === col ? mode : undefined}
          draft={activeCol === col ? draft : undefined}
          isInRange={col >= left && col <= right}
          hasHandle={handleCol === col}
          showsAbove={showsAbove}
          isGroupEnd={column.isGroupEnd}
          onDraft={onDraft}
        />
      ))}
      <Totals book={book} studentId={student.student_number} hasAttendance={hasAttendance} />
    </tr>
  );
});

const COLUMN = 6.25; // rem
const CLEAR = "scroll-mx-60"; // the keyboard scrolls a heading out from under the columns that stay in place

/** If a category is only one assessment with the same name. Then the name and the weight are shown once. */
const isOneColumn = ({ category, items }) => items.length === 1 && items[0].is_counted && items[0].title.trim().toLowerCase() === category.name.trim().toLowerCase();

/** About how many lines the name and weight of a category take. Anything longer is cut off, and shows on hover. */
const linesOf = ({ category, items }) => Math.ceil(((category.name.length + 5) * 0.5) / (items.length * COLUMN - 1.25));

function ColumnHeader({ column, isWhole = false, className }) {
  return (
    <th scope="col" rowSpan={isWhole ? 2 : undefined} className={cn("sticky z-[3] max-w-32 min-w-25 border-r border-b border-line bg-ground px-3 py-2 text-right align-bottom leading-tight", className)}>
      <FullText text={column.title} className={cn(CLEAR, "line-clamp-2 font-semibold")} />
      <span className="tabular mt-1 block text-sm font-normal text-ink-soft">out of {column.max_score}</span>
      <span className="tabular block text-sm font-normal text-ink-soft">{shareText(column)}</span>
    </th>
  );
}

export default function GradeTable({ book, students, groups, columns, attendance, grid, onEmail }) {
  const { sel, handlers, setDraft } = grid;
  const range = rangeOf(sel);
  const isWide = range.top !== range.bottom || range.left !== range.right;
  const shownTop = sel.fillTo === null ? range.top : Math.min(range.top, sel.fillTo);
  const shownBottom = sel.fillTo === null ? range.bottom : Math.max(range.bottom, sel.fillTo);

  const headerCell = "border-b border-line bg-ground";
  const isTall = groups.some((group) => !isOneColumn(group) && linesOf(group) > 1);
  const [groupHeight, groupTop] = isTall ? ["h-17", "top-17"] : ["h-10", "top-10"];
  const whole = new Set(groups.filter(isOneColumn).map(({ items }) => items[0].title));
  const groupHeaders = groups.map((group) => {
    const { category, items } = group;
    if (isOneColumn(group)) return <ColumnHeader key={category.id} column={items[0]} isWhole className={cn(isTall ? "h-39" : "h-32", "top-0 border-r-line-strong/50")} />;
    return (
      <th key={category.id} scope="colgroup" colSpan={items.length} className={cn("sticky top-0 z-[3] border-r border-b border-line border-r-line-strong/50 bg-ground px-2.5 text-left text-sm leading-tight font-bold text-(--cover)", groupHeight)}>
        {/* A long name must not make its columns wider */}
        <span style={{ maxWidth: `${items.length * COLUMN - 1.25}rem` }} className="sticky left-37 flex w-fit flex-wrap gap-x-1.5 sm:left-58.5">
          <FullText text={category.name} className={cn(CLEAR, "line-clamp-2")} /><span className="tabular font-normal">{percent(category.weight)}</span>
        </span>
      </th>
    );
  });

  return (
    <div className="max-h-[calc(100dvh-9rem)] min-h-64 overflow-auto overscroll-x-contain border-y border-line max-sm:-mx-(--edge) sm:rounded-2xl sm:border-x">
      <table
        role="grid"
        aria-label="Scores"
        aria-multiselectable="true"
        className="w-full border-separate border-spacing-0"
        {...handlers}
      >
        <colgroup>
          <col className="w-34 min-w-34 sm:w-56 sm:min-w-56" />
          {columns.map(({ title }) => <col key={title} className="w-25 min-w-25" />)}
          {attendance && <col className="w-27 min-w-27" />}
          <col className="w-27 min-w-27" />
          <col className="w-25 min-w-25" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 left-0 z-[4] w-34 min-w-34 border-r border-r-line-strong/50 px-3 pb-3 text-left align-bottom font-bold sm:w-56 sm:min-w-56 sm:px-5")}>
              Student
            </th>
            {groupHeaders}
            {attendance && (
              <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-27 border-r border-r-line-strong/50 px-2.5 pb-3 text-right align-bottom leading-tight font-semibold")}>
                <FullText text={attendance.name} className={cn(CLEAR, "line-clamp-2")} />
                <span className="tabular mt-1 block text-sm font-normal text-ink-soft">{percent(attendance.weight)}</span>
              </th>
            )}
            <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-27 px-3 pb-3 text-right align-bottom font-bold lg:right-25 lg:z-[4] lg:border-l")}>Percentage</th>
            <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-25 px-3 pb-3 text-right align-bottom font-bold lg:right-0 lg:z-[4]")}>{FINAL_GRADE}</th>
          </tr>
          <tr>
            {columns.filter(({ title }) => !whole.has(title)).map((column) => (
              <ColumnHeader key={column.title} column={column} className={cn("h-22", groupTop, column.isGroupEnd && "border-r-line-strong/50")} />
            ))}
          </tr>
        </thead>
        <tbody>
          {students.map((student, row) => {
            const isRowInRange = sel.isTouched && row >= shownTop && row <= shownBottom && (isWide || sel.fillTo !== null);
            const isActiveRow = row === sel.row;
            return (
              <StudentRow
                key={student.student_number}
                book={book}
                student={student}
                row={row}
                columns={columns}
                activeCol={isActiveRow ? sel.col : -1}
                mode={isActiveRow ? (sel.isTouched ? sel.mode : undefined) : undefined}
                draft={isActiveRow && sel.mode !== "select" ? sel.draft : undefined}
                left={isRowInRange ? range.left : -1}
                right={isRowInRange ? range.right : -2}
                handleCol={sel.isTouched && row === range.bottom ? range.right : -1}
                showsAbove={row >= students.length - 2 && row > 1}
                hasAttendance={Boolean(attendance)}
                onDraft={setDraft}
                onEmail={onEmail}
              />
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
