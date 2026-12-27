import { useState } from "react";
import { api } from "../../../api/client";
import Select from "../../../components/ui/Select";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { SEMESTERS, termLabel } from "../../../lib/classes";
import { cn } from "../../../lib/cn";
import { useApi } from "../../../lib/useApi";
import ResultList from "../../outcomes/ResultList";

const cellText = (result) => {
  if (result === "hidden") return "Too few students";
  return result ? `${result.attainment}%` : "Not enough data";
};
const term = (item) => termLabel({ academic_year: item.academic_year, semester: SEMESTERS[item.semester - 1] });

/**
 * Totals over the classes of all teachers. Flask sends no names, IDs or scores of students.
 * `group` is a program, or general education, where `programs` are the ones to choose from.
 */
export default function ProgramResults({ group, programs }) {
  const isGE = group.id === null;
  const [programId, setProgramId] = useState("");
  const [chosen, setChosen] = useState("");
  const { data, error, isLoading, reload } = useApi(`admin/results/${group.id}/${programId}/${chosen}`, () => {
    const [academic_year, semester] = chosen.split("/");
    const path = isGE ? "/api/admin/general_education/results" : `/api/admin/programs/${group.id}/results`;
    return api.get(path, { ...(chosen && { academic_year, semester }), ...(programId && { program_id: programId }) });
  });
  const students = isGE ? `students${programId ? ` of ${programs.find(({ id }) => String(id) === programId).code}` : ""}` : `students of ${group.code}`;
  const [terms, setTerms] = useState([]);
  if (data && data.terms.length !== terms.length) setTerms(data.terms); // keep the list while another term loads

  const cell = "tabular border-t border-line px-4 py-3 text-right whitespace-nowrap";
  const name = "sticky left-0 z-[1] min-w-44 border-r border-line px-4 py-3 text-left sm:min-w-56";
  return (
    <section className="mt-12">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-xl font-bold">Results</h3>
        {terms.length > 0 && (
          <div className="flex min-w-0 flex-wrap gap-3">
            {isGE && (
              <Select
                aria-label="Program"
                value={programId}
                onChange={setProgramId}
                options={[{ value: "", label: "Students of all programs" }, ...programs.map(({ id, code }) => ({ value: String(id), label: `Only ${code}` }))]}
              />
            )}
            <Select
              aria-label="Term"
              value={chosen}
              onChange={setChosen}
              options={[{ value: "", label: "All terms" }, ...terms.map((item) => ({ value: `${item.academic_year}/${item.semester}`, label: term(item) }))]}
            />
          </div>
        )}
      </div>
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {isLoading && <Skeleton className="mt-5 h-64" label="Loading results" />}
      {data && (
        <>
          <div className="mt-5">
            <ResultList
              outcomes={data.outcomes}
              target={data.target}
              note={({ is_partial, is_affected }) => (
                <>
                  {is_partial && "Small classes are left out, so nobody can be recognized. "}
                  {is_affected && <strong className="font-semibold text-warn">May be wrong, because a class has scores above the highest score. Its teacher sees which ones.</strong>}
                </>
              )}
            />
          </div>
          {data.classes.length === 0 ? (
            <p className="mt-6 text-ink-soft">No class is linked to these outcomes yet. Teachers link them in their own classes.</p>
          ) : (
            <div tabIndex={0} role="region" aria-label="Results per class" className="mt-8 overflow-x-auto rounded-2xl border border-line">
              <table className="w-full border-separate border-spacing-0">
                <caption className="sr-only">Share of students who reached {data.target}% per class and outcome</caption>
                <thead>
                  <tr>
                    <th scope="col" className={cn(name, "bg-ground font-bold")}>Class</th>
                    {data.outcomes.map((outcome) => <th key={outcome.id} scope="col" className="bg-ground px-4 py-3 text-right font-bold whitespace-nowrap">{outcome.code}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {data.classes.map((item) => (
                    <tr key={item.id}>
                      <th scope="row" className={cn(name, "border-t bg-sheet font-normal")}>
                        <span className="block font-semibold">{item.course_code} {item.section_code}</span>
                        <span className="block text-sm text-ink-soft">{term(item)}</span>
                      </th>
                      {data.outcomes.map(({ id }) => (
                        <td key={id} className={cn(cell, typeof item.results[id]?.attainment === "string" ? "font-semibold" : "text-ink-soft")}>{cellText(item.results[id])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-4 max-w-prose text-ink-soft">
            Each number is the share of {students} with a result who reached {data.target}%. Classes with fewer than {data.smallest_group} results
            show “Too few students”. Names and scores are never shown here.
          </p>
        </>
      )}
    </section>
  );
}
