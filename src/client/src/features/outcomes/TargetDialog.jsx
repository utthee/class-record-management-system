import { toast } from "sonner";
import { api } from "../../api/client";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { targetError } from "../../lib/outcomes";
import { listOutcomes } from "../../lib/programOutcomes";
import { useForm } from "../../lib/useForm";

const number = { inputMode: "numeric", suffix: "%", maxLength: 3, autoComplete: "off" };

/** The target of the class. `outcomes` is every LO: { code, is_own }. */
export function ClassTargetDialog({ section, target, outcomes, onSaved, onClose }) {
  const own = outcomes.filter(({ is_own }) => is_own).map(({ code }) => code);
  const form = useForm({
    initial: { target: String(target) },
    validate: (values) => ({ target: targetError(values.target) }),
    send: async (values) => {
      await api.put("/api/section/target", { ...section, target: Number(values.target) });
      toast.success("Class target saved");
      onSaved();
    },
  });
  return (
    <FormDialog
      title="Class target"
      description={`The result a student needs to reach a learning outcome.${own.length > 0 ? ` ${listOutcomes(own)} ${own.length === 1 ? "keeps its" : "keep their"} own target.` : ""} Scores and grades do not change.`}
      form={form}
      submitLabel="Save target"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Target" hint="From 1 to 100" {...number} {...form.field("target")} />
    </FormDialog>
  );
}

/** The target of one LO: its own, or the one of the class. */
export function OutcomeTargetDialog({ section, outcome, classTarget, onSaved, onClose }) {
  const form = useForm({
    initial: { isOwn: outcome.is_own, target: String(outcome.target) },
    validate: (values) => ({ target: values.isOwn ? targetError(values.target) : undefined }),
    send: async ({ isOwn, target }) => {
      await api.put("/api/section/learning_outcomes/target", {
        ...section, code: outcome.code, description: outcome.description, target: isOwn ? Number(target) : null,
      });
      toast.success(isOwn ? `LO${outcome.code} has its own target` : `LO${outcome.code} uses the class target`);
      onSaved();
    },
  });
  const { isOwn } = form.values;
  const choices = [
    { value: false, label: `Use class target (${classTarget}%)`, text: "It changes together with the class target." },
    { value: true, label: "Its own target", text: "The class target does not change it." },
  ];
  return (
    <FormDialog title={`Target of LO${outcome.code}`} description={outcome.description} form={form} submitLabel="Save target" sendingLabel="Saving…" onClose={onClose}>
      <fieldset>
        <legend className="sr-only">Which target to use</legend>
        <div className="divide-y divide-line rounded-xl border border-line-strong">
          {choices.map(({ value, label, text }) => (
            <label key={label} className="flex min-h-12 cursor-pointer items-start gap-3 px-4 py-3 hover:bg-ground">
              <input type="radio" name="target-kind" checked={isOwn === value} onChange={() => form.set("isOwn", value)} className="mt-0.5 size-5 shrink-0 accent-maroon" />
              <span><strong className="block font-semibold">{label}</strong><span className="text-ink-soft">{text}</span></span>
            </label>
          ))}
        </div>
      </fieldset>
      {isOwn && <TextField label={`Target of LO${outcome.code}`} hint="From 1 to 100" {...number} {...form.field("target")} />}
    </FormDialog>
  );
}
