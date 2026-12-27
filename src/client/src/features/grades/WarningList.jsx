/** Sentences from gradeWarnings, shown before grades are printed, exported or emailed. */
export default function WarningList({ warnings }) {
  if (warnings.length === 0) return null;
  return (
    <ul className="space-y-3">
      {warnings.map((text) => <li key={text} className="rounded-xl bg-warn-tint px-4 py-3 text-warn">{text}</li>)}
    </ul>
  );
}
