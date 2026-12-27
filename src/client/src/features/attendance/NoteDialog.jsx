import { TextArea } from "../../components/ui/Field";
import Button from "../../components/ui/Button";
import FormDialog from "../../components/ui/FormDialog";
import { useForm } from "../../lib/useForm";
import { statusOf } from "./attendance";

/** The note of one student on one class day. A mark that was a mistake can be removed here too. */
export default function NoteDialog({ student, mark, onSave, onClear, onClose }) {
  const form = useForm({
    initial: { note: mark.note ?? "" },
    validate: () => ({}),
    send: async ({ note }) => onSave(note.trim() || null),
  });
  return (
    <FormDialog title={`Note for ${student.first_name} ${student.last_name}`} form={form} submitLabel="Save note" sendingLabel="Saving…" onClose={onClose}>
      <TextArea label="Note" maxLength={200} hint="Only you see it, in the app and in the Excel file. Leave it empty to remove it." {...form.field("note")} />
      {mark.status && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <p>Marked <strong className="font-semibold">{statusOf(mark.status).label}</strong></p>
          <Button onClick={onClear}>Remove this mark</Button>
        </div>
      )}
    </FormDialog>
  );
}
