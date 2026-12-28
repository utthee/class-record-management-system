import { cn } from "../../lib/cn";
import { count } from "../../lib/count";
import { FINAL_GRADE, INCOMPLETE } from "../../lib/labels";
import Section from "./Section";
import { gradeBars } from "./overview";

function Bar({ name, students, most, className }) {
  return (
    <li className="flex min-w-0 flex-1 flex-col items-center">
      <span className="sr-only">{name}: {count(students, "student")}</span>
      <span aria-hidden="true" className="flex h-36 w-full flex-col items-center justify-end border-b border-line-strong">
        {students > 0 && <span className="tabular text-sm font-semibold">{students}</span>}
        <span className={cn("w-full max-w-10 rounded-t-md", className)} style={{ height: `${(students / most) * 80}%` }} />
      </span>
      <span aria-hidden="true" className="tabular mt-1 text-xs sm:text-sm">{name}</span>
    </li>
  );
}

/** How many students have each final grade. INC is apart, because it is not a grade. */
export default function GradeChart({ data }) {
  const { isSoFar, bars, most } = gradeBars(data);
  const { incomplete } = data.results;
  return (
    <Section
      title={isSoFar ? "Grades so far" : `${FINAL_GRADE}s`}
      note={isSoFar ? `Nobody has a final grade yet, so ${incomplete === 1 ? "the student is" : `all ${incomplete} students are`} ${INCOMPLETE}. This is how they are doing so far.` : null}
    >
      <div className="flex gap-3 sm:gap-6">
        <ul aria-label={isSoFar ? "Students per grade so far" : "Students per final grade"} className="flex min-w-0 flex-1 gap-1 sm:gap-2">
          {bars.map(({ grade, students }) => <Bar key={grade} name={grade} students={students} most={most} className="bg-(--cover)" />)}
        </ul>
        {!isSoFar && <ul aria-label="Students without a final grade" className="flex w-9 shrink-0 sm:w-12"><Bar name={INCOMPLETE} students={incomplete} most={most} className="bg-line-strong" /></ul>}
      </div>
    </Section>
  );
}
