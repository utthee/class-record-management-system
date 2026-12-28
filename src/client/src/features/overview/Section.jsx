import Button from "../../components/ui/Button";

/** A part of the Overview, with at most one Edit button. `label` says what it edits. */
export default function Section({ title, label, onEdit, note, children }) {
  return (
    <section>
      <div className="flex min-h-11 items-center justify-between gap-3">
        <h2 className="text-xl font-bold">{title}</h2>
        {onEdit && <Button className="text-sm" aria-label={`Edit ${label}`} onClick={onEdit}>Edit</Button>}
      </div>
      {note && <p className="text-ink-soft">{note}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}
