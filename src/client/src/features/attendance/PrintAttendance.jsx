import { PAPER_CELL, PaperTable, PrintPage } from "../../components/ui/PrintPage";
import { count } from "../../lib/count";
import { shortDate } from "../../lib/dates";
import { NOT_MARKED, sessionName, STATUSES } from "./attendance";

const HEADINGS = [{ name: "ID No." }, { name: "Name", wide: true }, ...STATUSES.map(({ label }) => ({ name: label })), { name: NOT_MARKED }, { name: "Rate" }];

/** The attendance of every student. `students` have their totals from Flask. */
export default function PrintAttendance({ classInfo, courseName, sessions, students, settings, teacher, onDone }) {
  const cell = `${PAPER_CELL} whitespace-nowrap`;
  const notes = (
    <p className="mt-1 text-[8.5pt]">
      {count(sessions.length, "class day")}, from {sessionName(sessions[0])} to {sessionName(sessions.at(-1))}.{" "}
      Present counts 100%, Late {settings.late_percent}% and Absent 0%. Excused and not marked days are left out of the rate.
      {students.some(({ joined_on }) => joined_on) && " Days before a student joined do not count as not marked."}
    </p>
  );
  return (
    <PrintPage onDone={onDone}>
      <PaperTable title="Attendance" classInfo={classInfo} courseName={courseName} teacher={teacher} notes={notes} headings={HEADINGS}>
        <tbody>
          {students.map((student) => (
            <tr key={student.enrollment_id} className="break-inside-avoid">
              <td className={cell}>{student.student_number}</td>
              <td className={PAPER_CELL}>
                {`${student.last_name}, ${student.first_name}`.toUpperCase()}
                {student.joined_on && <span className="text-[8pt] whitespace-nowrap"> Joined {shortDate(student.joined_on)}</span>}
              </td>
              {STATUSES.map(({ value }) => <td key={value} className={cell}>{student[value]}</td>)}
              <td className={cell}>{student.unmarked}</td>
              <td className={cell}>{student.rate === null ? "-" : `${student.rate}%`}</td>
            </tr>
          ))}
        </tbody>
      </PaperTable>
    </PrintPage>
  );
}
