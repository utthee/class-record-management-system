import { Plus, X } from "lucide-react";
import { api } from "../../api/client";
import Button, { IconButton } from "../../components/ui/Button";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { required, useForm } from "../../lib/useForm";

/** Adds a program together with its outcomes. `code` is filled in if students already use the program. */
export default function ProgramDialog({ code, onSaved, onClose }) {
  const form = useForm({
    initial: { code, name: "", outcomes: [{ code: "PO1", description: "" }] },
    validate: ({ code, name, outcomes }) => {
      const errors = { code: required(code, "Enter the code of the program"), name: required(name, "Enter the name of the program") };
      const codes = outcomes.map((outcome) => outcome.code.trim().toUpperCase());
      outcomes.forEach((outcome, index) => {
        errors[`code${index}`] = required(outcome.code, "Enter a code") ?? (codes.indexOf(codes[index]) < index ? "Already used" : undefined);
        errors[`description${index}`] = required(outcome.description, "Describe this outcome");
      });
      return errors;
    },
    send: async (values) => {
      await api.post("/api/admin/programs", values);
      onSaved(values.code.trim().toUpperCase());
    },
  });
  const { values, set, errors } = form;

  const change = (index, key) => (text) => {
    set("outcomes", values.outcomes.map((outcome, i) => (i === index ? { ...outcome, [key]: text } : outcome)));
    set(`${key}${index}`, undefined);
  };
  const remove = (index) => {
    set("outcomes", values.outcomes.filter((_, i) => i !== index));
    values.outcomes.forEach((_, i) => ["code", "description"].forEach((key) => set(`${key}${i}`, undefined)));
  };

  return (
    <FormDialog
      title={code ? `Set up ${code}` : "Add program"}
      description="A program needs at least one outcome. You can add more later."
      form={form}
      submitLabel="Save program"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Program code" maxLength={10} hint="The same code as in the student details, such as BSCS" readOnly={code !== ""} {...form.field("code")} />
      <TextField label="Program name" maxLength={128} {...form.field("name")} />
      <ol className="space-y-5">
        {values.outcomes.map((outcome, index) => (
          <li key={index}>
            <fieldset className="rounded-2xl border border-line p-4">
              <legend className="sr-only">Outcome {index + 1}</legend>
              <div className="flex items-start gap-2">
                <TextField label="Outcome code" maxLength={10} value={outcome.code} error={errors[`code${index}`]} onChange={change(index, "code")} className="flex-1" />
                {values.outcomes.length > 1 && <IconButton icon={X} label={`Remove outcome ${index + 1}`} className="mt-8" onClick={() => remove(index)} />}
              </div>
              <TextField label="Outcome description" maxLength={500} value={outcome.description} error={errors[`description${index}`]} onChange={change(index, "description")} className="mt-4" />
            </fieldset>
          </li>
        ))}
      </ol>
      <Button icon={Plus} onClick={() => set("outcomes", [...values.outcomes, { code: `PO${values.outcomes.length + 1}`, description: "" }])}>Add another outcome</Button>
    </FormDialog>
  );
}
