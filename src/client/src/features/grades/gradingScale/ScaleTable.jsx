import { cn } from "../../../lib/cn";
import { rangesOf, SCALE_LABELS } from "../../../lib/gradingScale";
import { FINAL_GRADE } from "../../../lib/labels";

/** Which percentages get which grade. */
export default function ScaleTable({ minimums, className }) {
  const cell = "border-b border-line py-2 text-left";
  return (
    <table className={cn("tabular w-full max-w-sm", className)}>
      <thead>
        <tr>
          <th scope="col" className={cn(cell, "pr-6 font-semibold")}>{FINAL_GRADE}</th>
          <th scope="col" className={cn(cell, "font-semibold")}>Percentage</th>
        </tr>
      </thead>
      <tbody>
        {rangesOf(minimums).map(({ grade, text }) => (
          <tr key={grade}>
            <th scope="row" className={cn(cell, "pr-6 font-bold")}>{grade}</th>
            <td className={cell}>{text}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** "Custom scale" stands out. The other names are only a note. */
export function ScaleLabel({ status }) {
  return status === "custom"
    ? <span className="rounded-full bg-maroon-tint px-3 py-1 text-sm font-semibold whitespace-nowrap text-maroon-deep">{SCALE_LABELS.custom}</span>
    : <span className="text-ink-soft">{SCALE_LABELS[status]}</span>;
}
