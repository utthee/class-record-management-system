import { useId } from "react";
import Select from "../../components/ui/Select";
import { groupKey } from "../../lib/programOutcomes";
import { count } from "../../lib/count";

/** Shows the name of the only program, or a list to choose from. General education (GE) is in it too. */
export default function ProgramPicker({ programs, value, onChange }) {
  const id = useId();
  const label = (program) => `${program.is_ge ? "General education" : program.code}, ${count(program.student_count, "student")} in this class`;
  if (programs.length === 1) return <p className="text-lg font-semibold">{label(programs[0])}</p>;
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
      <label htmlFor={id} className="font-semibold">Outcomes of</label>
      <Select id={id} value={value} onChange={onChange} options={programs.map((program) => ({ value: groupKey(program), label: label(program) }))} />
    </div>
  );
}
