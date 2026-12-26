import { useId } from "react";
import Select from "../../components/ui/Select";
import { count } from "../../lib/programOutcomes";

/** Shows the name of the only program, or a list to choose from. */
export default function ProgramPicker({ programs, value, onChange }) {
  const id = useId();
  const label = (program) => `${program.code}, ${count(program.student_count, "student")} in this class`;
  if (programs.length === 1) return <p className="text-lg font-semibold">{label(programs[0])}</p>;
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
      <label htmlFor={id} className="font-semibold">Program</label>
      <Select id={id} value={value} onChange={onChange} options={programs.map((program) => ({ value: program.code, label: label(program) }))} />
    </div>
  );
}
