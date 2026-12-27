import { ArrowRight, ChevronRight, Pencil, SkipForward, Undo2 } from "lucide-react";
import Button from "../../components/ui/Button";
import { FIELD_NAMES, rowName } from "../../lib/studentImport";

const SHOWN = 50;

function Changes({ changes }) {
  return (
    <ul className="mt-1 space-y-1">
      {Object.entries(changes).map(([field, [from, to]]) => (
        <li key={field} className="flex flex-wrap items-center gap-x-2">
          <span className="text-ink-soft">{FIELD_NAMES[field]}:</span>
          <span className="break-all">{from ?? "empty"}</span>
          <ArrowRight size={16} role="img" aria-label="changes to" className="shrink-0 text-ink-soft" />
          <strong className="font-semibold break-all">{to}</strong>
        </li>
      ))}
    </ul>
  );
}

function Row({ row, group, actions }) {
  const { values, result, line } = row;
  const name = rowName(row);
  const about = `${name}, row ${line}`;
  return (
    <li className="flex flex-col gap-3 py-4 sm:flex-row sm:items-start sm:gap-6">
      <div className="min-w-0 flex-1">
        <p><strong className="text-lg font-semibold break-words">{name}</strong> <span className="tabular text-ink-soft">{values.student_number || "No ID"}</span></p>
        <p className="text-sm text-ink-soft">Row {line} in the file</p>
        {group === "error" && (
          <ul className="mt-1 text-bad">{Object.entries(result.errors).map(([field, message]) => <li key={field} className="font-semibold">{message}</li>)}</ul>
        )}
        {group === "similar" && (
          <p className="mt-1 text-warn">
            <strong className="font-semibold">Same name and nearly the same ID as:</strong>{" "}
            {result.similar.map((other) => `${other.first_name} ${other.last_name} (${other.student_number})`).join(", ")}
          </p>
        )}
        {result?.is_different && <p className="mt-1 text-warn">The details in the file are different from the saved ones. The saved ones stay.</p>}
        {result?.changes && group === "changed" && <Changes changes={result.changes} />}
      </div>
      <div className="flex flex-wrap gap-2">
        {group === "similar" && <Button onClick={() => actions.confirm(row)} aria-label={`Different person: ${about}`}>Different person</Button>}
        {(group === "error" || group === "similar") && <Button icon={Pencil} onClick={() => actions.fix(row)} aria-label={`Fix ${about}`}>Fix</Button>}
        {group === "skipped"
          ? <Button icon={Undo2} onClick={() => actions.unskip(row)} aria-label={`Use again: ${about}`}>Use again</Button>
          : (group === "error" || group === "similar" || group === "changed") && <Button icon={SkipForward} onClick={() => actions.skip(row)} aria-label={`Skip ${about}`}>Skip</Button>}
      </div>
    </li>
  );
}

/** One list of the preview. `isOpen` is for lists that need attention. */
export default function ImportGroup({ group, title, text, rows, isOpen, actions }) {
  if (!rows) return null;
  return (
    <details open={isOpen} className="group border-t border-line py-4">
      <summary className="flex min-h-11 cursor-pointer list-none items-center rounded-xl text-xl font-bold [&::-webkit-details-marker]:hidden">
        <ChevronRight size={20} aria-hidden="true" className="mr-2 shrink-0 text-ink-soft transition-transform group-open:rotate-90" />
        {title} <span className="ml-2 text-lg font-semibold text-ink-soft">{rows.length}</span>
      </summary>
      {text && <p className="max-w-prose text-ink-soft">{text}</p>}
      <ul className="mt-1 divide-y divide-line">
        {rows.slice(0, SHOWN).map((row) => <Row key={row.key} row={row} group={group} actions={actions} />)}
      </ul>
      {rows.length > SHOWN && <p className="pt-3 text-ink-soft">and {rows.length - SHOWN} more</p>}
    </details>
  );
}
