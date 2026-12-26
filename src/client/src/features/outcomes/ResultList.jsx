import { count } from "../../lib/programOutcomes";
import CodeChip from "./CodeChip";

/** Results per PO. `note` explains an outcome further, for example where its result comes from. */
export default function ResultList({ outcomes, target, note }) {
  return (
    <ul className="grid gap-x-12 gap-y-6 lg:grid-cols-2">
      {outcomes.map((outcome) => {
        const { id, code, description, result } = outcome;
        return (
          <li key={id}>
            <div className="flex items-start gap-3">
              <CodeChip>{code}</CodeChip>
              <p className="min-w-0 flex-1 pt-1 break-words">{description}</p>
              {result
                ? <p className="tabular text-2xl leading-tight font-bold">{result.attainment}%</p>
                : <p className="pt-1 font-semibold text-ink-soft">Not enough data</p>}
            </div>
            <div aria-hidden="true" className="mt-3 h-3 rounded-full bg-ground">
              <div className="h-full rounded-full bg-(--cover)" style={{ width: `${result?.attainment ?? 0}%` }} />
            </div>
            <p className="mt-2 text-ink-soft">
              {result && `${result.reached} of ${count(result.students, "student")} with a result reached ${target}%. Average ${result.average}%. `}
              {note?.(outcome)}
            </p>
          </li>
        );
      })}
    </ul>
  );
}
