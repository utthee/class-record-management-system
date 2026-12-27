import { useEffect } from "react";
import { createPortal } from "react-dom";
import SchoolLogo from "../../components/ui/SchoolLogo";
import { FULL_NAME } from "../../lib/app";
import { countingName, percent } from "../../lib/assessments";
import { count } from "../../lib/count";
import { shortDate } from "../../lib/dates";
import { rangesOf } from "../../lib/gradingScale";
import { FINAL_GRADE, finalGrade, GRADE_SO_FAR, INCOMPLETE, soFar } from "../../lib/labels";
import { useSchoolLogo } from "../../lib/schoolLogo";
import { NOT_MARKED, sessionName, STATUSES } from "../attendance/attendance";

const ROWS_PER_PAGE = 20;

function remarksFor({ final_grade, is_incomplete }) {
  if (is_incomplete) return "Incomplete";
  return Number(final_grade) <= 3 ? "Passing" : "Failed";
}

/**
 * The attendance of every student, on pages of its own after the grades. The title and notes are in the head of
 * the table, because the browser repeats that on every page.
 */
function AttendancePages({ classInfo, courseName, attendance: { sessions, students, settings }, cell }) {
  const headings = ["ID No.", "Name", ...STATUSES.map(({ label }) => label), NOT_MARKED, "Rate"];
  const hasLate = students.some(({ joined_on }) => joined_on);
  return (
    <table className="tabular w-full break-before-page border-collapse">
      <thead>
        <tr>
          <td colSpan={headings.length} className="pb-3">
            <h2 className="mb-2 text-center text-[16pt] font-bold">Attendance</h2>
            <p>
              <strong>{classInfo.course_code} {classInfo.section_code}, {courseName}</strong><br />
              SY {classInfo.academic_year}, {classInfo.semester}. {count(sessions.length, "class day")}, from {sessionName(sessions[0])} to {sessionName(sessions.at(-1))}
            </p>
            <p className="mt-1 text-[9pt]">
              Present counts 100%, Late {settings.late_percent}% and Absent 0%. Excused and not marked days are left out of the rate.
              {hasLate && " Days before a student joined do not count as not marked."}
            </p>
          </td>
        </tr>
        <tr>{headings.map((title) => <th key={title} scope="col" className={`${cell} ${title === "Name" ? "w-full" : ""}`}>{title}</th>)}</tr>
      </thead>
      <tbody>
        {students.map((student) => (
          <tr key={student.enrollment_id} className="break-inside-avoid">
            <td className={`${cell} whitespace-nowrap`}>{student.student_number}</td>
            <td className={cell}>
              {`${student.last_name}, ${student.first_name}`.toUpperCase()}
              {student.joined_on && <span className="block text-[9pt]">Joined {shortDate(student.joined_on)}</span>}
            </td>
            {STATUSES.map(({ value }) => <td key={value} className={cell}>{student[value]}</td>)}
            <td className={cell}>{student.unmarked}</td>
            <td className={cell}>{student.rate === null ? "-" : `${student.rate}%`}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * The Report of Grades. It is only on the page while printing: it opens the
 * print window, then calls onDone. The rest of the app is hidden on paper.
 */
export default function PrintReport({ classInfo, courseName, students, minimums, categories, attendance, teacher, onDone }) {
  const logo = useSchoolLogo();
  const isReady = logo !== undefined; // or the logo could be missing on paper
  useEffect(() => {
    if (!isReady) return undefined;
    document.documentElement.dataset.printing = "";
    window.addEventListener("afterprint", onDone);
    // Give the browser a moment to lay out the report
    const timer = setTimeout(() => window.print(), 100);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("afterprint", onDone);
      delete document.documentElement.dataset.printing;
    };
  }, [onDone, isReady]);

  const hasIncomplete = students.some(({ is_incomplete }) => is_incomplete);
  const headings = ["No.", "ID No.", "Name", "Percentage", FINAL_GRADE, ...(hasIncomplete ? [GRADE_SO_FAR] : []), "Remarks"];
  const pages = [];
  for (let start = 0; start < students.length; start += ROWS_PER_PAGE) pages.push({ start, rows: students.slice(start, start + ROWS_PER_PAGE) });
  const cell = "border border-black px-2 py-1.5 text-left";

  const details = <><strong>{classInfo.course_code} {classInfo.section_code}, {courseName}</strong><br />SY {classInfo.academic_year}, {classInfo.semester}</>;
  const university = "Mindanao State University - Iligan Institute of Technology";

  return createPortal(
    <div id="print-report" className="hidden bg-white text-[11pt] leading-snug text-black print:block">
      {pages.map(({ start, rows }, index) => (
        <section key={start} className="break-after-page last:break-after-auto">
          {index === 0 && !logo && (
            <header className="mb-5 text-center">
              <p>{university}</p>
              <h1 className="mt-2 text-[16pt] font-bold">Report of Grades</h1>
            </header>
          )}
          {/* With the logo, the first page has everything beside it, which is not higher than without it */}
          <div className={index === 0 && logo ? "mb-5 flex gap-5" : "mb-3 flex justify-between gap-6"}>
            {index === 0 && logo && <SchoolLogo className="h-[0.95in] self-start" />}
            {index === 0 && logo ? (
              <header className="mr-auto min-w-0">
                <p>{university}</p>
                <h1 className="mb-1 text-[16pt] leading-tight font-bold">Report of Grades</h1>
                <p>{details}</p>
              </header>
            ) : <p>{details}</p>}
            <p className={`whitespace-nowrap ${index === 0 && logo ? "self-end" : ""}`}>Page {index + 1} of {pages.length}</p>
          </div>
          <table className="tabular w-full border-collapse">
            <thead>
              <tr>
                {headings.map((title) => <th key={title} scope="col" className={cell}>{title}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((student, row) => (
                <tr key={student.student_number} className="break-inside-avoid">
                  <td className={cell}>{start + row + 1}</td>
                  <td className={`${cell} whitespace-nowrap`}>{student.student_number}</td>
                  <td className={cell}>{`${student.last_name}, ${student.first_name}`.toUpperCase()}</td>
                  <td className={`${cell} whitespace-nowrap`}>{student.percentage === null ? "-" : student.is_incomplete ? soFar(student.percentage) : student.percentage}</td>
                  <td className={cell}>{student.final_grade ?? "-"}</td>
                  {hasIncomplete && <td className={`${cell} whitespace-nowrap`}>{student.grade_so_far && soFar(student.grade_so_far)}</td>}
                  <td className={cell}>{remarksFor(student)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {index === pages.length - 1 && (
            <div className="break-inside-avoid">
              <p className="mt-3">***** NOTHING FOLLOWS *****</p>
              {hasIncomplete && (
                <p className="mt-2 text-[9pt]">{INCOMPLETE}: some counted work is not scored yet, so there is no {finalGrade}. The result so far leaves it out and can still change.</p>
              )}
              <table className="tabular mt-5 w-full table-fixed border-collapse text-[8pt]">
                <caption className="mb-1 text-left text-[9pt] font-bold">Grading scale of this class</caption>
                <tbody>
                  <tr>{rangesOf(minimums).map(({ grade }) => <th key={grade} scope="col" className="border border-black px-1 py-0.5">{grade}</th>)}</tr>
                  <tr>{rangesOf(minimums).map(({ grade, text }) => <td key={grade} className="border border-black px-1 py-0.5 text-center">{text}</td>)}</tr>
                </tbody>
              </table>
              <table className="tabular mt-3 border-collapse text-[8pt]">
                <caption className="mb-1 text-left text-[9pt] font-bold">Grade categories of this class</caption>
                <thead>
                  <tr>{["Category", "Weight", "Assessments count"].map((title) => <th key={title} scope="col" className="border border-black px-2 py-0.5 text-left">{title}</th>)}</tr>
                </thead>
                <tbody>
                  {categories.map((category) => (
                    <tr key={category.id}>{[category.name, percent(category.weight), countingName(category)].map((text, column) => <td key={column} className="border border-black px-2 py-0.5">{text}</td>)}</tr>
                  ))}
                </tbody>
              </table>
              <table className="mt-6 w-full border-collapse">
                <tbody>
                  <tr>{["Date received", "Department", "College/School", "Registrar"].map((title) => <th key={title} className={`${cell} w-1/4`}>{title}</th>)}</tr>
                  <tr>{["a", "b", "c", "d"].map((key) => <td key={key} className={`${cell} h-14 align-top text-[9pt]`}>Signature</td>)}</tr>
                </tbody>
              </table>
              <div className="mt-14 flex items-end justify-between">
                <p className="w-64 border-t border-black pt-1 text-center"><strong>{teacher}</strong><br />Faculty</p>
                <p className="text-[9pt]">Printed {new Date().toLocaleString("en-US", { dateStyle: "long", timeStyle: "short" })}<br />{FULL_NAME}</p>
              </div>
            </div>
          )}
        </section>
      ))}
      {attendance && <AttendancePages classInfo={classInfo} courseName={courseName} attendance={attendance} cell={cell} />}
    </div>,
    document.body,
  );
}
