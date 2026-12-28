import { useState } from "react";
import Notice from "../../components/ui/Notice";
import { groupKey, listOutcomes, unlinkedOutcomes } from "../../lib/programOutcomes";
import CodeChip from "./CodeChip";
import LinkGrid from "./LinkGrid";
import LinkList from "./LinkList";
import ProgramPicker from "./ProgramPicker";

/** The boxes of one program, with a list to choose another one. With `warns`, it names the LOs that have no link in any of them. */
export default function LinkGroup({ programs, learningOutcomes, setLink, warns = false, as: Heading = "h3" }) {
  const [chosen, setChosen] = useState(groupKey(programs[0]));
  const program = programs.find((item) => groupKey(item) === chosen);
  const unlinked = warns ? unlinkedOutcomes({ learning_outcomes: learningOutcomes, programs }) : [];
  const grid = { learningOutcomes, outcomes: program.outcomes, setLink };
  const kind = programs.every(({ is_ge }) => is_ge) ? "general education" : "program";
  return (
    <div className="space-y-6">
      <ProgramPicker programs={programs} value={chosen} onChange={setChosen} />
      {unlinked.length > 0 && (
        <Notice title={`${listOutcomes(unlinked)} ${unlinked.length === 1 ? "has" : "have"} no ${kind} outcome.`}>
          Links are optional, but {unlinked.length === 1 ? "it does" : "they do"} not count in {kind} results.
        </Notice>
      )}
      <LinkGrid {...grid} programCode={program.is_ge ? "general education" : program.code} />
      <LinkList {...grid} />
      <section className="hidden sm:block">
        <Heading className="text-xl font-bold">Outcomes of {program.is_ge ? "general education" : program.code}</Heading>
        <ul className="mt-2 divide-y divide-line">
          {program.outcomes.map(({ id, code, description }) => (
            <li key={id} className="flex gap-4 py-3">
              <CodeChip>{code}</CodeChip>
              <span className="max-w-prose min-w-0 pt-1 break-words">{description}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
