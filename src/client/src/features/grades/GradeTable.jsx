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
      <td role="gridcell" aria-label={`${label}${isPending ? ", not final" : ""}`} className={cn(style, "font-bold lg:border-l", PERCENTAGE, isPending && "text-ink-soft")}>
        <span className="block leading-tight">{percentage === null ? "–" : `${percentage}%`}</span>
        {isIncomplete && percentage !== null && <span className={note}>so far</span>}
      </td>
      <td role="gridcell" aria-label={gradeLabel} className={cn(style, "font-semibold", FINAL, isPending && "text-ink-soft")}>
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
      <th scope="row" className="sticky left-0 z-[2] border-r border-b border-line border-r-line-strong/50 bg-sheet px-3 py-1 text-left font-normal sm:px-5 lg:max-[1600px]:pr-3 lg:max-[1600px]:pl-4">
        {/* Only the heading decides how wide the column is, so a long name takes more lines and never pushes the scores away */}
        <span className="flex items-center gap-3 contain-inline-size lg:max-[1600px]:gap-2">
          <Avatar firstName={student.first_name} lastName={student.last_name} className="hidden size-10 text-sm sm:grid lg:max-[1600px]:hidden" />
          <span className="min-w-0 flex-1 leading-tight">
            <span title={`${student.last_name}, ${student.first_name}`} className="line-clamp-4 font-semibold wrap-anywhere">{student.last_name}, {student.first_name}</span>
            <span className="tabular hidden text-sm text-ink-soft sm:block">{student.student_number}</span>
          </span>
          <IconButton icon={Mail} label={`Email grades to ${student.first_name} ${student.last_name}`} onClick={() => onEmail(student)} className="-mr-3 hidden text-ink-soft lg:grid" />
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
// On laptops the student column is narrower and has no picture, so more scores fit
const STUDENT = "w-34 min-w-34 sm:w-60 sm:min-w-60 lg:w-52 lg:min-w-52 min-[1600px]:w-72 min-[1600px]:min-w-72";
const AFTER_STUDENT = "left-37 sm:left-62.5 lg:left-54.5 min-[1600px]:left-74.5";
// The last columns stay in place. They overlap a little, and the last one goes past the edge, or what scrolls
// under them shows in a gap: browsers may paint such a column a pixel or two too narrow
const PERCENTAGE = "lg:right-[calc(6.25rem-10px)]";
const FINAL = "lg:-right-1 lg:pr-4";
const CLEAR = "scroll-mr-60 scroll-ml-74.5"; // the keyboard scrolls a heading out from under the columns that stay in place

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
        <span style={{ maxWidth: `${items.length * COLUMN - 1.25}rem` }} className={cn("sticky flex w-fit flex-wrap gap-x-1.5", AFTER_STUDENT)}>
          <FullText text={category.name} className={cn(CLEAR, "line-clamp-2")} /><span className="tabular font-normal">{percent(category.weight)}</span>
        </span>
      </th>
    );
  });

  return (
    // The border is on top of the table. Browsers cut off the columns that stay in place a little earlier than the scores
    // that scroll under them, and the border covers that edge
    <div className="relative isolate after:pointer-events-none after:absolute after:inset-0 after:z-10 after:border-y after:border-line max-sm:-mx-(--edge) sm:after:rounded-2xl sm:after:border-x">
      <div className="max-h-[calc(100dvh-9rem)] min-h-64 overflow-auto overscroll-x-contain sm:rounded-2xl">
        <table
          role="grid"
          aria-label="Scores"
          aria-multiselectable="true"
          className="w-full border-separate border-spacing-0"
          {...handlers}
        >
          <colgroup>
            <col className={STUDENT} />
            {columns.map(({ title }) => <col key={title} className="w-25 min-w-25" />)}
            {attendance && <col className="w-27 min-w-27" />}
            <col className="w-27 min-w-27" />
            <col className="w-25 min-w-25" />
          </colgroup>
          <thead>
            <tr>
              <th scope="col" rowSpan={2} className={cn(headerCell, STUDENT, "sticky top-0 left-0 z-[4] border-r border-r-line-strong/50 px-3 pb-3 text-left align-bottom font-bold sm:px-5 lg:max-[1600px]:pl-4")}>
                Student
              </th>
              {groupHeaders}
              {attendance && (
                <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-27 border-r border-r-line-strong/50 px-2.5 pb-3 text-right align-bottom leading-tight font-semibold")}>
                  <FullText text={attendance.name} className={cn(CLEAR, "line-clamp-2")} />
                  <span className="tabular mt-1 block text-sm font-normal text-ink-soft">{percent(attendance.weight)}</span>
                </th>
              )}
              <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-27 px-3 pb-3 text-right align-bottom font-bold lg:z-[4] lg:border-l", PERCENTAGE)}>Percentage</th>
              <th scope="col" rowSpan={2} className={cn(headerCell, "sticky top-0 z-[3] min-w-25 px-3 pb-3 text-right align-bottom font-bold lg:z-[4]", FINAL)}>{FINAL_GRADE}</th>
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
    </div>
  );
}
