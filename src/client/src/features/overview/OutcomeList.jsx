import { useState } from "react";
import { count } from "../../lib/count";
import CodeChip from "../outcomes/CodeChip";
import { showPercent } from "../outcomes/learningOutcomes";
import Section from "./Section";
import TargetsDialog from "./TargetsDialog";

/** Every learning outcome with its target and how much of the class reached it. */
export default function OutcomeList({ classInfo, data, onSaved }) {
  const [isEditing, setIsEditing] = useState(false);
  const { learning_outcomes: outcomes, class_target: target } = data;
  if (outcomes.length === 0) return null; // Needs attention has a link to add them
  return (
    <Section title="Learning outcomes" label="learning outcome targets" onEdit={() => setIsEditing(true)} note={`The class target is ${target}%.`}>
      <ul className="divide-y divide-line border-y border-line">
        {outcomes.map(({ id, code, description, target: goal, is_own: isOwn, result, assessments }) => (
          <li key={id} className="flex items-start gap-3 py-3">
            <CodeChip>LO{code}</CodeChip>
            <div className="min-w-0 flex-1 sm:flex sm:gap-6">
              <div className="min-w-0 flex-1">
                <p className="line-clamp-2 wrap-anywhere" title={description}>{description}</p>
                <p className="tabular text-sm text-ink-soft">
                  {isOwn ? <strong className="font-semibold text-maroon-deep">Own target {goal}%</strong> : `Target ${goal}%`}, {assessments === 0 ? "no assessments" : count(assessments, "assessment")}
                </p>
              </div>
              <p className="shrink-0 max-sm:mt-1 sm:w-28 sm:text-right">
                {result
                  ? <><strong className="tabular text-xl leading-tight font-bold">{showPercent(result.attainment)}</strong> <span className="text-sm text-ink-soft sm:block">reached it</span></>
                  : <span className="text-sm text-ink-soft">No result yet</span>}
              </p>
            </div>
          </li>
        ))}
      </ul>
      {isEditing && (
        <TargetsDialog
          classInfo={classInfo}
          classTarget={target}
          outcomes={outcomes}
          onClose={() => setIsEditing(false)}
          onSaved={() => {
            setIsEditing(false);
            onSaved();
          }}
        />
      )}
    </Section>
  );
}
