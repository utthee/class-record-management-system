import { count } from "../../lib/programOutcomes";

/** Shows the name of the only program, or a list to choose from. */
export default function ProgramPicker({ programs, value, onChange }) {
  const label = (program) => `${program.code}, ${count(program.student_count, "student")} in this class`;
  if (programs.length === 1) return <p className="text-lg font-semibold">{label(programs[0])}</p>;
  return (
    <label className="flex flex-wrap items-center gap-x-3 gap-y-1 font-semibold">
      Program
      <select value={value} onChange={(e) => onChange(e.target.value)} className="h-11 max-w-full min-w-0 rounded-full border border-line-strong bg-sheet px-4 font-medium">
        {programs.map((program) => <option key={program.code} value={program.code}>{label(program)}</option>)}
      </select>
    </label>
  );
}
