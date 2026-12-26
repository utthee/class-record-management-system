import Button from "../../components/ui/Button";

const small = "text-sm";

/** "Target 75%" with a clear label if it is the own target of the LO, and a button to change it. */
export default function OutcomeTarget({ outcome, onChange }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span className="tabular">Target {outcome.target}%</span>
      {outcome.is_own
        ? <span className="rounded-full bg-maroon-tint px-3 py-1 text-sm font-semibold whitespace-nowrap text-maroon-deep">Own target</span>
        : <span className="text-sm text-ink-soft">Class target</span>}
      <Button className={small} aria-label={`Change target of LO${outcome.code}`} onClick={onChange}>Change</Button>
    </div>
  );
}

export function ClassTarget({ target, onChange }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <p className="text-lg font-semibold">Class target <span className="tabular">{target}%</span></p>
      <Button className={small} aria-label="Change class target" onClick={onChange}>Change</Button>
    </div>
  );
}
