import CodeChip from "./CodeChip";
import { showPercent } from "./learningOutcomes";

/**
 * One outcome: who reached the target, and the average as a separate number. `attainment` and
 * `average` are null without results. `details` is below the description, and `children` at the end.
 */
export default function OutcomeResult({ code, description, details, attainment, average, averageLabel, children }) {
  const hasResult = attainment !== null;
  return (
    <li>
      <div className="flex items-start gap-3">
        <CodeChip>{code}</CodeChip>
        <div className="min-w-0 flex-1 pt-1">
          <p className="break-words">{description}</p>
          {details}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        {hasResult ? (
          <>
            <p><strong className="tabular text-2xl leading-tight font-bold">{showPercent(attainment)}</strong> <span className="font-semibold">reached the target</span></p>
            <p className="text-ink-soft">{averageLabel} <strong className="tabular font-semibold text-ink">{showPercent(average)}</strong></p>
          </>
        ) : <p className="font-semibold text-ink-soft">Not enough data</p>}
      </div>
      <div aria-hidden="true" className="mt-2 h-3 rounded-full bg-ground">
        <div className="h-full rounded-full bg-(--cover)" style={{ width: `${Math.min(100, attainment ?? 0)}%` }} />
      </div>
      <div className="mt-2 text-ink-soft">{children}</div>
    </li>
  );
}
