import { Target } from "lucide-react";
import { useState } from "react";
import { AttentionLine } from "../../components/ui/AttentionList";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { groupKey, listOutcomes, NEEDS_SETUP } from "../../lib/programOutcomes";
import { namedHighScoreItem } from "../grades/gradeAttention";
import MissingPrograms from "./MissingPrograms";
import ProgramPicker from "./ProgramPicker";
import ResultList from "./ResultList";
import { useProgramOutcomes } from "./useProgramOutcomes";

const sourceFor = ({ is_ge }) => ({ linked, result }) => {
  if (linked.length === 0) return "No learning outcome is linked to it.";
  const names = listOutcomes(linked);
  return result ? `From ${names}.` : `No student${is_ge ? "" : " of this program"} has a scored assessment for ${names} yet.`;
};

/** Results of the class per PO, from the learning outcomes that are linked to it. */
export default function ProgramOutcomesView({ classInfo, nameOf, onCorrect }) {
  const [chosen, setChosen] = useState(null);
  const { data, error, isLoading, reload } = useProgramOutcomes(classInfo);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="pt-6"><Skeleton className="h-96" label="Loading results" /></div>;
  if (data.programs.length === 0) {
    return <EmptyState icon={Target} title={data.needs_setup ? "This course needs setup" : `No ${data.is_ge ? "general education" : "program"} outcomes yet`} text={data.needs_setup ? NEEDS_SETUP : "An admin adds the outcomes. Then you can link your learning outcomes to them."} />;
  }

  const program = data.programs.find((item) => groupKey(item) === chosen) ?? data.programs[0];
  return (
    <div className="space-y-6 pt-6">
      <AttentionLine items={[namedHighScoreItem(data.high_scores, nameOf, onCorrect)].filter(Boolean)} />
      <ProgramPicker programs={data.programs} value={groupKey(program)} onChange={setChosen} />
      <ResultList outcomes={program.outcomes} target={data.target} note={sourceFor(program)} />
      <div className="max-w-prose space-y-2 border-t border-line pt-4 text-ink-soft">
        <p>A student's result is the average of the linked learning outcomes. Program outcomes have their own target of {data.target}%, which is the same in every class. {program.is_ge ? "Every student counts for general education." : "Each student only counts for their own program."}</p>
        <MissingPrograms data={data} />
      </div>
    </div>
  );
}
