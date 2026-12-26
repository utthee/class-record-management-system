import { Target } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { classUrl } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { summarizeOutcomes } from "../../lib/outcomes";
import { linkedPrograms } from "../../lib/programOutcomes";
import { sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";

const format = (value) => `${value.toFixed(2)}%`;

/** Results per learning outcome, from the scores saved on the server. */
export default function OutcomesView({ section, details }) {
  const [targetText, setTargetText] = useState("60");
  const { data, error, isLoading, reload } = useApi(classUrl(section, "outcomes"), async () => {
    const [results, { programs }] = await Promise.all([api.get("/api/achievements", section), api.get("/api/section/program_outcomes", section)]);
    return { students: sortStudents(results.data), programs };
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="px-4 pt-6 sm:px-0"><Skeleton className="h-96" label="Loading results" /></div>;

  const target = Math.min(100, Math.max(0, Number(targetText) || 0));
  const outcomes = summarizeOutcomes(data.students, target);
  if (outcomes.length === 0) {
    return <EmptyState icon={Target} title="No results yet" text="Link assessments to learning outcomes in Classwork to see results here." />;
  }

  const cell = "tabular border-b border-line px-4 py-3 text-right whitespace-nowrap";
  const name = "sticky left-0 z-[1] border-b border-r border-line px-4 py-3 text-left";
  return (
    <div className="pt-6">
      <div className="px-4 sm:px-0">
        <label className="flex flex-wrap items-center gap-3 font-semibold">
          Class target
          <span className="relative">
            <input
              value={targetText}
              onChange={(e) => setTargetText(e.target.value.replace(/[^\d.]/g, ""))}
              onBlur={() => setTargetText(String(target))}
              inputMode="decimal"
              className="tabular h-11 w-24 rounded-xl border border-line-strong pr-9 pl-4"
            />
            <span aria-hidden="true" className="absolute inset-y-0 right-4 grid place-items-center font-normal text-ink-soft">%</span>
          </span>
        </label>

        <ul className="mt-6 grid gap-x-12 gap-y-6 lg:grid-cols-2">
          {outcomes.map(({ code, average, reached, attainment }) => (
            <li key={code}>
              <div className="flex items-start gap-3">
                <span className="grid h-8 w-12 shrink-0 place-items-center rounded-lg bg-(--cover) text-sm font-bold text-white">LO{code}</span>
                <div className="min-w-0 flex-1 pt-1">
                  <p>{details.learning_outcomes[code - 1]}</p>
                  {data.programs.length > 0 && <p className="text-ink-soft">{linkedPrograms(data.programs, code).join("; ") || "No program outcome linked"}</p>}
                </div>
                <p className="tabular text-2xl leading-tight font-bold">{format(attainment)}</p>
              </div>
              <div aria-hidden="true" className="mt-3 h-3 rounded-full bg-ground">
                <div className="h-full rounded-full bg-(--cover)" style={{ width: `${Math.min(100, attainment)}%` }} />
              </div>
              <p className="mt-2 text-ink-soft">{reached} of {data.students[0].total_students} students reached the target. {average === null ? "Nothing is scored yet." : `Class average ${format(average)}.`}</p>
            </li>
          ))}
        </ul>
      </div>

      <div tabIndex={0} role="region" aria-label="Results per student" className="mt-8 max-h-[calc(100dvh-9rem)] overflow-auto border-y border-line sm:rounded-2xl sm:border-x">
        <table className="w-full border-separate border-spacing-0">
          <caption className="sr-only">Average result of each student per learning outcome</caption>
          <thead>
            <tr>
              <th scope="col" className={cn(name, "sticky top-0 z-[2] bg-ground font-bold")}>Student</th>
              {outcomes.map(({ code }) => <th key={code} scope="col" className={cn(cell, "sticky top-0 bg-ground font-bold")}>LO{code}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.students.map((student) => (
              <tr key={student.student_id}>
                <th scope="row" className={cn(name, "bg-sheet font-medium")}>{student.last_name}, {student.first_name}</th>
                {outcomes.map(({ code }) => {
                  const result = student.clo_info.find((o) => o.learning_outcome_code === code)?.average_normalized ?? null;
                  return <td key={code} className={cn(cell, (result === null || result < target) && "text-ink-soft")}>{result === null ? "No result" : format(result)}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="px-4 pt-3 text-ink-soft sm:px-0">Work that is not scored yet is left out.</p>
    </div>
  );
}
