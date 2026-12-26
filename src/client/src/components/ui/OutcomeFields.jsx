import { Plus, X } from "lucide-react";
import { useAddedFocus } from "../../lib/useAddedFocus";
import Button, { IconButton } from "./Button";
import { TextArea } from "./Field";

/**
 * A list of outcomes to describe, one per row. `label(index)` names a row, `canRemove(index)`
 * says if it has a remove button, and `note` is shown above the add button.
 */
export default function OutcomeFields({ outcomes, label, errors, onChange, canRemove, onRemove, onAdd, note }) {
  const { listRef, addRef } = useAddedFocus(outcomes.length);
  return (
    <>
      <ol ref={listRef} className="space-y-5">
        {outcomes.map((text, index) => (
          <li key={index} className="flex items-start gap-2">
            <TextArea label={label(index)} value={text} error={errors[`outcome${index}`]} onChange={(value) => onChange(index, value)} className="min-w-0 flex-1" />
            {canRemove(index) && (
              <IconButton icon={X} label={`Remove ${label(index).toLowerCase().replace(/\(.*\)/, (code) => code.toUpperCase())}`} className="mt-8" onClick={() => onRemove(index)} />
            )}
          </li>
        ))}
      </ol>
      {note && <p className="text-ink-soft">{note}</p>}
      <Button ref={addRef} icon={Plus} onClick={onAdd}>Add outcome</Button>
    </>
  );
}
