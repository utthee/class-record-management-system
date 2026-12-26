import { TriangleAlert } from "lucide-react";
import { totalWeight } from "../../lib/assessments";

/** A reminder that never blocks the teacher. */
export default function WeightNotice({ assessments }) {
  const total = totalWeight(assessments);
  if (assessments.length === 0 || total === 100) return null;
  return (
    <p className="flex items-start gap-3 rounded-2xl bg-warn-tint px-4 py-3 text-warn">
      <TriangleAlert size={22} aria-hidden="true" className="mt-0.5 shrink-0" />
      <span>
        <strong className="font-semibold">Weights add up to {total}%, not 100%.</strong> You can keep working, but final
        percentages will be too {total < 100 ? "low" : "high"} until this is fixed.
      </span>
    </p>
  );
}
