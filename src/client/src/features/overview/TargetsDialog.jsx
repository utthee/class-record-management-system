import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { classApi, classUrl } from "../../lib/classes";
import { useForm } from "../../lib/useForm";
import { targetError } from "../outcomes/learningOutcomes";

const number = { inputMode: "numeric", suffix: "%", maxLength: 3, autoComplete: "off" };

/** The target of the class and of every LO, saved together. An LO without a number uses the one of the class. */
export default function TargetsDialog({ classInfo, classTarget, outcomes, onSaved, onClose }) {
  const nameOf = ({ id }) => `outcome${id}`;
  const form = useForm({
    initial: { target: String(classTarget), ...Object.fromEntries(outcomes.map((outcome) => [nameOf(outcome), outcome.is_own ? String(outcome.target) : ""])) },
    validate: (values) => ({
      target: targetError(values.target),
      ...Object.fromEntries(outcomes.map((outcome) => [nameOf(outcome), values[nameOf(outcome)].trim() ? targetError(values[nameOf(outcome)]) : undefined])),
    }),
    send: async (values) => {
      await api.put(classApi(classInfo, "targets"), {
        target: Number(values.target),
        learning_outcomes: outcomes.map((outcome) => ({ id: outcome.id, target: values[nameOf(outcome)].trim() ? Number(values[nameOf(outcome)]) : null })),
      });
      toast.success("Targets saved");
      onSaved();
    },
  });
  return (
    <FormDialog
      title="Edit targets"
      description="The result a student needs to reach a learning outcome. Scores and grades do not change."
      form={form}
      submitLabel="Save targets"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Class target" hint="From 1 to 100" {...number} {...form.field("target")} />
      <fieldset>
        <legend className="font-semibold">Own targets</legend>
        <p className="text-ink-soft">Leave one empty to use the class target.</p>
        <div className="mt-3 space-y-4">
          {outcomes.map((outcome) => (
            <div key={outcome.id} className="grid grid-cols-[minmax(0,1fr)_7rem] items-end gap-4">
              <p className="self-center wrap-anywhere"><strong className="font-semibold">LO{outcome.code}</strong> <span className="text-ink-soft">{outcome.description}</span></p>
              <TextField label={<span className="sr-only">Own target of LO{outcome.code}</span>} placeholder={targetError(form.values.target) ? "" : form.values.target.trim()} {...number} {...form.field(nameOf(outcome))} />
            </div>
          ))}
        </div>
      </fieldset>
      <p className="text-ink-soft">To change the outcomes themselves, <Link to={classUrl(classInfo, "edit")} className="font-semibold text-maroon underline underline-offset-4">edit the class</Link>.</p>
    </FormDialog>
  );
}
