import { toast } from "sonner";
import { api } from "../../api/client";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { TYPES } from "../../lib/assessments";
import { classApi } from "../../lib/classes";
import { finalGrade } from "../../lib/labels";
import { required, useForm } from "../../lib/useForm";

/** 0.25 and "25" describe the same share. Two decimals are kept. */
const toPercent = (fraction) => String(Math.round(fraction * 10000) / 100);
const toFraction = (text) => Math.round(Number(text) * 100) / 10000;

const today = () => {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((part) => String(part).padStart(2, "0")).join("-");
};

function checkPercent(text, name) {
  const missing = required(text, `Enter the ${name}`);
  if (missing) return missing;
  const value = Number(text);
  if (!(value > 0)) return "Enter a number above 0";
  return value > 100 ? "This can't be more than 100%" : undefined;
}

/** `item` is the assessment being edited, or null for a new one. */
export default function AssessmentDialog({ section, item, assessments, learningOutcomes, onSaved, onClose }) {
  const others = assessments.filter((other) => other !== item);
  const form = useForm({
    initial: {
      title: item?.title ?? "",
      type: item?.type ?? "",
      date: item?.date_given ?? today(),
      maxScore: item ? String(item.max_score) : "",
      weight: item ? toPercent(item.weight) : "",
      description: item?.description ?? "",
      outcome: item?.learning_outcome_ids?.[0] ?? null,
    },
    validate: (values) => ({
      title:
        required(values.title, "Enter a title") ??
        (others.some(({ title }) => title.toLowerCase() === values.title.trim().toLowerCase())
          ? "This class already has an assessment with this title"
          : undefined),
      type: required(values.type, "Choose a type"),
      date: required(values.date, "Choose the date"),
      maxScore: /^[1-9]\d{0,5}$/.test(values.maxScore.trim()) ? undefined : "Enter a whole number above 0",
      weight: checkPercent(values.weight, "weight"),
      description: required(values.description, "Add a short description"),
      // Classes from before learning outcomes were required still get assessments
      outcome: values.outcome === null && learningOutcomes.length > 0 ? "Choose a learning outcome" : undefined,
    }),
    send: async (values) => {
      const body = {
        title: values.title.trim(),
        type: values.type,
        date_given: values.date,
        max_score: Number(values.maxScore),
        weight: toFraction(values.weight),
        description: values.description.trim(),
        learning_outcome_ids: values.outcome === null ? [] : [values.outcome],
      };
      if (item) await api.put(classApi(section, `assessments/${item.id}`), body);
      else await api.post(classApi(section, "assessments"), body);
      toast.success(item ? "Assessment saved" : "Assessment added");
      onSaved();
    },
  });
  const { values, field, errors } = form;

  const otherWeight = Math.round(others.reduce((sum, { weight }) => sum + weight, 0) * 1000) / 10;
  const changesGrades = item && (values.weight !== toPercent(item.weight) || values.maxScore !== String(item.max_score));

  return (
    <FormDialog
      title={item ? "Edit assessment" : "Add assessment"}
      form={form}
      submitLabel={item ? "Save changes" : "Add assessment"}
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Title" maxLength={100} {...field("title")} />
      <div className="grid gap-5 sm:grid-cols-2">
        <SelectField label="Type" placeholder="Choose a type" options={TYPES.map(({ name }) => name)} {...field("type")} />
        <TextField label="Date" type="date" {...field("date")} />
        <TextField label="Highest score" inputMode="numeric" {...field("maxScore")} />
        <TextField
          label="Weight"
          inputMode="decimal"
          suffix="%"
          hint={others.length > 0 ? `Everything else adds up to ${otherWeight}%` : "Its share of the final grade"}
          {...field("weight")}
        />
      </div>
      {changesGrades && (
        <p role="status" className="rounded-xl bg-warn-tint px-4 py-3 text-warn">
          Every student's percentage and {finalGrade} will be recalculated with the new values.
        </p>
      )}
      <TextField label="Description" maxLength={128} {...field("description")} />
      <fieldset aria-describedby={errors.outcome ? "outcome-error" : undefined}>
        <legend className="mb-1.5 font-semibold">Learning outcome</legend>
        {learningOutcomes.length === 0 && <p className="text-ink-soft">This class has none yet. You can save this now and link it later.</p>}
        <div className="divide-y divide-line rounded-xl border border-line-strong empty:hidden">
          {learningOutcomes.map(({ id, code, description }) => (
            <label key={id} className="flex min-h-12 cursor-pointer items-center gap-3 px-4 py-2.5 hover:bg-ground">
              <input
                type="radio"
                name="outcome"
                checked={values.outcome === id}
                onChange={() => form.set("outcome", id)}
                aria-invalid={errors.outcome ? true : undefined}
                className="size-5 shrink-0 accent-maroon"
              />
              <span><strong className="font-semibold">LO{code}</strong> {description}</span>
            </label>
          ))}
        </div>
        {errors.outcome && <p id="outcome-error" className="mt-1.5 text-sm font-semibold text-bad">{errors.outcome}</p>}
      </fieldset>
    </FormDialog>
  );
}
