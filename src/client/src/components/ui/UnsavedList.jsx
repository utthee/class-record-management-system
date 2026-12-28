const REASONS = { waiting: "Still saving", saving: "Still saving", failed: "Not saved" };

/** Names every student and assessment that is holding things up. */
export default function UnsavedList({ items, nameOf }) {
  return (
    <ul className="mt-4 max-h-72 divide-y divide-line overflow-y-auto rounded-2xl border border-line">
      {items.map(({ studentId, title, status, message }) => (
        <li key={`${studentId} ${title}`} className="px-4 py-3">
          <p className="font-semibold">{nameOf(studentId)}</p>
          <p className="text-ink-soft">{title}: {status === "invalid" ? message : REASONS[status]}</p>
        </li>
      ))}
    </ul>
  );
}
