import { TextField } from "../../../components/ui/Field";
import { FAILING_GRADE, PASSING_GRADES, rangesOf, scaleErrors, toMinimums } from "../../../lib/gradingScale";

/** The lowest percentage of each grade, with the range that it gives while typing. */
export default function ScaleFields({ form }) {
  const isUsable = Object.keys(scaleErrors(form.values)).length === 0;
  const ranges = isUsable ? rangesOf(toMinimums(form.values)) : null;
  return (
    <>
      <div className="grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-3 sm:gap-x-5">
        {PASSING_GRADES.map((grade, index) => (
          <TextField key={grade} label={`${grade} starts at`} inputMode="decimal" suffix="%" maxLength={6} autoComplete="off" hint={ranges?.[index].text ?? "\u00a0"} {...form.field(grade)} />
        ))}
      </div>
      <p className="text-ink-soft"><strong className="font-semibold text-ink">{FAILING_GRADE}</strong> is everything lower. The grades themselves can&apos;t change.</p>
    </>
  );
}
