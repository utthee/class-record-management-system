import { Target } from "lucide-react";
import { useState } from "react";
import Notice from "../../components/ui/Notice";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { classUrl } from "../../lib/classes";
import { groupKey, listOutcomes, unlinkedOutcomes, NEEDS_SETUP } from "../../lib/programOutcomes";
import SetupNotice from "../classes/SetupNotice";
import { useClass } from "../classes/useClass";
import CodeChip from "./CodeChip";
import LinkGrid from "./LinkGrid";
import LinkList from "./LinkList";
import MissingPrograms from "./MissingPrograms";
import ProgramPicker from "./ProgramPicker";
import { useLinks } from "./useLinks";
import { useProgramOutcomes } from "./useProgramOutcomes";

function Links({ classInfo, data }) {
  const [chosen, setChosen] = useState(groupKey(data.programs[0]));
  const { programs, setLink, status } = useLinks(classInfo, data);
  const program = programs.find((item) => groupKey(item) === chosen);
  const unlinked = unlinkedOutcomes({ ...data, programs });
  const grid = { learningOutcomes: data.learning_outcomes, outcomes: program.outcomes, setLink };

  return (
    <div className="mt-6 space-y-6">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <ProgramPicker programs={programs} value={chosen} onChange={setChosen} />
        <p role="status" className="text-ink-soft">{status}</p>
      </div>
      {unlinked.length > 0 && (
        <Notice title={`${listOutcomes(unlinked)} ${unlinked.length === 1 ? "has" : "have"} no program outcome.`}>
          Links are optional, but {unlinked.length === 1 ? "it does" : "they do"} not count in program results.
        </Notice>
      )}
      <LinkGrid {...grid} programCode={program.code} />
      <LinkList {...grid} />
      <section className="hidden sm:block">
        <h3 className="text-xl font-bold">Outcomes of {program.is_ge ? "general education" : program.code}</h3>
        <ul className="mt-2 divide-y divide-line">
          {program.outcomes.map(({ id, code, description }) => (
            <li key={id} className="flex gap-4 py-3">
              <CodeChip>{code}</CodeChip>
              <span className="max-w-prose min-w-0 pt-1 break-words">{description}</span>
            </li>
          ))}
        </ul>
      </section>
      <div className="space-y-2 text-ink-soft"><MissingPrograms data={data} /></div>
    </div>
  );
}

export default function OutcomesTab() {
  const { classInfo } = useClass();
  const { data, error, isLoading, reload } = useProgramOutcomes(classInfo);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="p-6 sm:p-10"><Skeleton className="h-96" label="Loading outcomes" /></div>;

  const hasOutcomes = data.learning_outcomes.length > 0;
  return (
    <div className="mx-auto max-w-6xl px-5 py-8 sm:px-10 sm:py-10">
      <h2 className="text-2xl font-bold">Link to program outcomes</h2>
      <p className="mt-1 max-w-prose text-ink-soft">Tick the program outcomes that each learning outcome supports. Every tick is saved right away. Grades do not change.</p>
      {!hasOutcomes && <div className="mt-6"><SetupNotice item={classInfo} /></div>}
      {hasOutcomes && data.programs.length === 0 && (
        <EmptyState icon={Target} title={data.needs_setup ? "This course needs setup" : "No program outcomes yet"} text={data.needs_setup ? NEEDS_SETUP : "An admin adds the outcomes. Then you can link them here."} as="h3" />
      )}
      {hasOutcomes && data.programs.length > 0 && <Links key={classUrl(classInfo)} classInfo={classInfo} data={data} />}
    </div>
  );
}
