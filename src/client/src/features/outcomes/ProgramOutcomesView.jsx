import { Target } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { listOutcomes } from "../../lib/programOutcomes";
import HighScoreNotice from "../grades/HighScoreNotice";
import MissingPrograms from "./MissingPrograms";
import ProgramPicker from "./ProgramPicker";
import ResultList from "./ResultList";
import { useProgramOutcomes } from "./useProgramOutcomes";

const source = ({ linked, result }) => {
  if (linked.length === 0) return "No learning outcome is linked to it.";
  const names = listOutcomes(linked);
  return result ? `From ${names}.` : `No student of this program has a scored assessment for ${names} yet.`;
};

/** Results of the class per PO, from the learning outcomes that are linked to it. */
export default function ProgramOutcomesView({ section, nameOf, onCorrect }) {
  const [chosen, setChosen] = useState(null);
  const { data, error, isLoading, reload } = useProgramOutcomes(section);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="px-4 pt-6 sm:px-0"><Skeleton className="h-96" label="Loading results" /></div>;
  if (data.programs.length === 0) {
    return <EmptyState icon={Target} title="No program outcomes yet" text="An admin adds the programs and their outcomes. Then you can link your learning outcomes to them." />;
  }

  const program = data.programs.find(({ code }) => code === chosen) ?? data.programs[0];
  return (
    <div className="space-y-6 px-4 pt-6 sm:px-0">
      <HighScoreNotice scores={data.high_scores} nameOf={nameOf} onCorrect={onCorrect} />
      <ProgramPicker programs={data.programs} value={program.code} onChange={setChosen} />
      <ResultList outcomes={program.outcomes} target={data.target} note={source} />
      <div className="max-w-prose space-y-2 border-t border-line pt-4 text-ink-soft">
        <p>A student's result is the average of the linked learning outcomes. Program outcomes have their own target of {data.target}%, which is the same in every class. Each student only counts for their own program.</p>
        <MissingPrograms data={data} />
      </div>
    </div>
  );
}
