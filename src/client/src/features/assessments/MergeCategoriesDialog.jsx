import { toast } from "sonner";
import { api } from "../../api/client";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { COUNTING, percent, totalWeight } from "../../lib/assessments";
import { classApi } from "../../lib/classes";
import { FieldError, required, useForm } from "../../lib/useForm";
import { useGradeChanges } from "./useGradeChanges";

/** Puts other categories into `category`. Their weights are added together. */
export default function MergeCategoriesDialog({ classInfo, category, categories, onSaved, onClose }) {
  const others = categories.filter((other) => other !== category);
  const changes = useGradeChanges({
    request: (body) => api.post(classApi(classInfo, "categories/merge"), body),
    onSaved: () => {
      toast.success("Categories merged");
      onSaved();
    },
  });
  const form = useForm({
    initial: { fromIds: [], name: category.name, counting: category.counting },
    validate: ({ fromIds, name }) => ({
      fromIds: fromIds.length === 0 ? "Choose at least one category" : undefined,
      name: required(name, "Enter a name"),
    }),
    send: async ({ fromIds, name, counting }) => {
      try {
        await changes.send({ into_id: category.id, from_ids: fromIds, name: name.trim(), counting });
      } catch (error) {
        throw error.code === "same_name" ? new FieldError("name", error.message) : error;
      }
    },
  });
  const { fromIds, counting } = form.values;
  const toggle = (id) => form.set("fromIds", fromIds.includes(id) ? fromIds.filter((other) => other !== id) : [...fromIds, id]);
  const total = totalWeight([category, ...others.filter(({ id }) => fromIds.includes(id))]);

  return (
    <>
      <FormDialog
        title={`Merge into ${category.name}`}
        description="All assessments go into one category, and the weights are added together. You see the old and new grades before anything is saved."
        form={form}
        submitLabel="See grades"
        sendingLabel="Checking…"
        onClose={onClose}
      >
        <fieldset aria-describedby={form.errors.fromIds ? "merge-error" : undefined}>
          <legend className="mb-1.5 font-semibold">Merge these categories</legend>
          <div className="divide-y divide-line rounded-xl border border-line-strong">
            {others.map(({ id, name, weight }) => (
              <label key={id} className="flex min-h-12 cursor-pointer items-center gap-3 px-4 py-2.5 hover:bg-ground">
                <input
                  type="checkbox"
                  checked={fromIds.includes(id)}
                  onChange={() => toggle(id)}
                  aria-invalid={form.errors.fromIds ? true : undefined}
                  className="size-5 shrink-0 accent-maroon"
                />
                <span className="min-w-0 flex-1 wrap-anywhere">{name}</span>
                <span className="tabular text-ink-soft">{percent(weight)}</span>
              </label>
            ))}
          </div>
          {form.errors.fromIds && <p id="merge-error" className="mt-1.5 text-sm font-semibold text-bad">{form.errors.fromIds}</p>}
        </fieldset>
        <TextField label="Name" maxLength={100} {...form.field("name")} />
        <SelectField label="Assessments count" options={COUNTING} hint={COUNTING.find(({ value }) => value === counting).text} {...form.field("counting")} />
        <p role="status">New weight: <strong className="tabular font-semibold">{total}%</strong></p>
      </FormDialog>
      {changes.dialog}
    </>
  );
}
