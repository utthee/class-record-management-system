import { ChevronDown } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { classUrl } from "../../lib/classes";
import { PASSING_GRADES, SCALE_LABELS } from "../../lib/gradingScale";
import ScaleTable from "../grades/gradingScale/ScaleTable";
import Section from "./Section";

/** The grading scale in one line. It opens to the whole table. */
export default function ScaleSection({ classInfo, scale }) {
  const navigate = useNavigate();
  return (
    <Section
      title="Grading scale"
      label="grading scale"
      onEdit={scale.can_change ? () => navigate(classUrl(classInfo, "scale")) : null}
      note={scale.can_change ? null : "Only administrators decide on the scale right now."}
    >
      <details className="group border-y border-line">
        <summary className="flex min-h-11 list-none items-center gap-3 py-2 [&::-webkit-details-marker]:hidden">
          <span className="tabular min-w-0 flex-1">
            <strong className="font-semibold">{SCALE_LABELS[scale.status]}</strong><span className="text-ink-soft">, {PASSING_GRADES.at(-1)} from {scale.minimums.at(-1)}%</span>
          </span>
          <ChevronDown size={20} aria-hidden="true" className="shrink-0 transition-transform group-open:rotate-180 motion-reduce:transition-none" />
        </summary>
        <ScaleTable minimums={scale.minimums} className="mb-4" />
      </details>
    </Section>
  );
}
