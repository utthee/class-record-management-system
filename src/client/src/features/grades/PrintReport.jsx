import { PAPER_CELL, PaperTable, PrintPage } from "../../components/ui/PrintPage";
import { countingName, percent } from "../../lib/assessments";
import { rangesOf } from "../../lib/gradingScale";
import { FINAL_GRADE, INCOMPLETE, statusOf } from "../../lib/labels";

const HEADINGS = [{ name: "No." }, { name: "ID No." }, { name: "Name", wide: true }, { name: "Percentage" }, { name: FINAL_GRADE }, { name: "Remarks" }];
const LAST_ROWS = 2; // these stay on the page of the signatures, so no page has only signatures

const Row = ({ student, number }) => {
  const cell = `${PAPER_CELL} whitespace-nowrap`;
  return (
    <tr className="break-inside-avoid">
      <td className={cell}>{number}</td>
      <td className={cell}>{student.student_number}</td>
      <td className={PAPER_CELL}>{`${student.last_name}, ${student.first_name}`.toUpperCase()}</td>
      {/* An incomplete grade has no percentage yet. The one so far does not belong in this document */}
      <td className={cell}>{student.is_incomplete ? "" : student.percentage}</td>
      <td className={`${cell} font-semibold`}>{student.final_grade}</td>
      <td className={cell}>{statusOf(student)}</td>
    </tr>
  );
};

const SignatureLine = ({ children, className }) => <p className={`border-t border-black pt-0.5 text-center text-[9pt] ${className}`}>{children}</p>;

/** The document that teachers submit. It has only final grades. Attendance is printed on the Attendance tab. */
export default function PrintReport({ classInfo, courseName, students, minimums, categories, teacher, onDone }) {
  const end = Math.max(0, students.length - LAST_ROWS);
  const rows = students.map((student, index) => <Row key={student.student_number} student={student} number={index + 1} />);
  const small = "border border-black px-1 py-px text-center";
  return (
    <PrintPage onDone={onDone}>
      <PaperTable title="Report of Grades" classInfo={classInfo} courseName={courseName} teacher={teacher} headings={HEADINGS}>
        <tbody>{rows.slice(0, end)}</tbody>
        <tbody className="break-inside-avoid">
          {rows.slice(end)}
          <tr>
            <td colSpan={HEADINGS.length} className="pt-1">
              <p className="text-center text-[8pt]">***** NOTHING FOLLOWS *****</p>
              <table className="mt-1 w-full table-fixed border-collapse text-[7.5pt] leading-tight">
                <caption className="text-left font-bold">Grading scale of this class</caption>
                <tbody>
                  <tr>{rangesOf(minimums).map(({ grade }) => <th key={grade} scope="col" className={small}>{grade}</th>)}</tr>
                  <tr>{rangesOf(minimums).map(({ grade, text }) => <td key={grade} className={small}>{text}</td>)}</tr>
                </tbody>
              </table>
              <p className="mt-1 text-[7.5pt] leading-tight">
                <strong>Grade categories:</strong> {categories.map((category) => `${category.name} ${percent(category.weight)} (${countingName(category).toLowerCase()})`).join(", ")}.
                {students.some(({ is_incomplete }) => is_incomplete) && ` ${INCOMPLETE}: some counted work is still missing.`}
              </p>
              <div className="mt-7 flex justify-between">
                <SignatureLine className="w-[45%]"><strong>{teacher}</strong><br />Teacher</SignatureLine>
                <SignatureLine className="w-[25%]">Date</SignatureLine>
              </div>
              <table className="mt-2 w-full table-fixed border-collapse text-[8pt]">
                <tbody>
                  <tr>{["Date received", "Department", "College/School", "Registrar"].map((title) => <th key={title} scope="col" className={`${PAPER_CELL} py-px`}>{title}</th>)}</tr>
                  <tr>{["a", "b", "c", "d"].map((key) => <td key={key} className={`${PAPER_CELL} h-8 align-top text-[7pt]`}>{key === "a" ? "" : "Signature"}</td>)}</tr>
                </tbody>
              </table>
            </td>
          </tr>
        </tbody>
      </PaperTable>
    </PrintPage>
  );
}
