import { cn } from "../../lib/cn";
import { INCOMPLETE, STATUS } from "../../lib/labels";
import { includedText, whyIncomplete } from "./overview";

/** The class in one row of numbers. While counted work is missing, the results are only so far. */
export default function ResultSummary({ data }) {
  const { average, passing, failing, incomplete, attendance_rate: rate } = data.results;
  const isSoFar = incomplete > 0;
  const reason = whyIncomplete(data);
  const facts = [
    [isSoFar ? "Class average so far" : "Class average", average === null ? "–" : `${average}%`],
    [isSoFar ? STATUS.passing_so_far : STATUS.passed, passing],
    [isSoFar ? STATUS.failing_so_far : STATUS.failed, failing],
    [INCOMPLETE, incomplete, includedText(data)],
    ...(rate === null ? [] : [["Attendance rate", `${rate}%`]]),
  ];
  return (
    <section aria-label="Summary">
      <dl className={cn("grid grid-cols-2 gap-x-6 border-y border-line sm:grid-cols-3", facts.length === 5 ? "lg:grid-cols-5" : "lg:grid-cols-4")}>
        {facts.map(([name, value, note], index) => (
          // The average has the first row of a phone if the others fill the rest
          <div key={name} className={cn("flex flex-col-reverse justify-end py-4", index === 0 && facts.length === 5 && "max-sm:col-span-2")}>
            <dt className="text-ink-soft">{note ? <><strong className="font-semibold text-ink">{name}</strong>, {note}</> : name}</dt>
            <dd className="tabular text-3xl leading-tight font-bold tracking-tight">{value}</dd>
          </div>
        ))}
      </dl>
      {reason && <p className="mt-2 text-ink-soft">{reason}</p>}
    </section>
  );
}
