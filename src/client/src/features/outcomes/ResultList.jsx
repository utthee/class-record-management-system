import { count } from "../../lib/programOutcomes";
import OutcomeResult from "./OutcomeResult";

/** Results per PO. `note` explains an outcome further, for example where its result comes from. */
export default function ResultList({ outcomes, target, averageLabel = "Class average", note }) {
  return (
    <ul className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
      {outcomes.map((outcome) => {
        const { id, code, description, result } = outcome;
        return (
          <OutcomeResult key={id} code={code} description={description} attainment={result?.attainment ?? null} average={result?.average} averageLabel={averageLabel}>
            {result && `${result.reached} of ${count(result.students, "student")} with a result reached ${target}%. `}
            {note?.(outcome)}
          </OutcomeResult>
        );
      })}
    </ul>
  );
}
