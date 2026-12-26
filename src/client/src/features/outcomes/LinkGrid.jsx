import { useRef } from "react";
import { cn } from "../../lib/cn";

const STEPS = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };

/** The table for larger screens: a row per LO and a column per PO. Arrow keys move, Space ticks. */
export default function LinkGrid({ learningOutcomes, outcomes, programCode, setLink }) {
  const table = useRef(null);

  const move = (e, row, col) => {
    const step = STEPS[e.key];
    if (!step || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    table.current.querySelector(`[data-box="${row + step[0]}/${col + step[1]}"]`)?.focus();
  };

  const name = "sticky left-0 z-[1] w-full min-w-64 border-r border-line px-4 py-3 text-left";
  return (
    <div className="hidden overflow-x-auto rounded-2xl border border-line sm:block">
      <table ref={table} className="w-full border-separate border-spacing-0">
        <caption className="sr-only">Links between the learning outcomes and the outcomes of {programCode}</caption>
        <thead>
          <tr>
            <th scope="col" className={cn(name, "bg-ground font-bold")}>Learning outcome</th>
            {outcomes.map(({ id, code, description }) => (
              <th key={id} scope="col" title={description} className="min-w-20 bg-ground px-3 py-3 text-center font-bold whitespace-nowrap">{code}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {learningOutcomes.map((learningOutcome, row) => (
            <tr key={learningOutcome.code}>
              <th scope="row" className={cn(name, "border-t bg-sheet font-normal")}>
                <strong className="font-semibold">LO{learningOutcome.code}</strong> {learningOutcome.description}
              </th>
              {outcomes.map((outcome, col) => (
                <td key={outcome.id} className="border-t border-line p-0 text-center">
                  {/* The whole cell can be clicked */}
                  <label className="grid min-h-14 cursor-pointer place-items-center hover:bg-ground">
                    <input
                      type="checkbox"
                      data-box={`${row}/${col}`}
                      aria-label={`Link LO${learningOutcome.code} to ${outcome.code}`}
                      checked={outcome.linked.includes(learningOutcome.code)}
                      onChange={(e) => setLink(outcome, learningOutcome, e.target.checked)}
                      onKeyDown={(e) => move(e, row, col)}
                      className="size-6 accent-(--cover)"
                    />
                  </label>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
