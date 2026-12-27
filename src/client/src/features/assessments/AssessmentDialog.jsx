import { toast } from "sonner";
import { api } from "../../api/client";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { examsIn, percent, TYPES } from "../../lib/assessments";
import { classApi } from "../../lib/classes";
import { finalGrade } from "../../lib/labels";
import { required, useForm } from "../../lib/useForm";
import { useGradeChanges } from "./useGradeChanges";

const today = () => {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((part) => String(part).padStart(2, "0")).join("-");
};

/** `item` is the assessment being edited, or null for a new one. A new one starts in categoryId, if there is one. */
export default function AssessmentDialog({ classInfo, item, categoryId = null, assessments, categories, learningOutcomes, onSaved, onClose }) {
  const others = assessments.filter((other) => other !== item);
  const changes = useGradeChanges({
    request: (body) => (item ? api.put(classApi(classInfo, `assessments/${item.id}`), body) : api.post(classApi(classInfo, "assessments"), body)),
    onSaved: () => {
      toast.success(item ? "Assessment saved" : "Assessment added");
      onSaved();
    },
  });
  const firstCategory = item?.category_id ?? categoryId ?? (categories.length === 1 ? categories[0].id : null);
  const form = useForm({
    initial: {
      title: item?.title ?? "",
      type: item?.type ?? "",
      date: item?.date_given ?? today(),
      maxScore: item ? String(item.max_score) : "",
      category: firstCategory === null ? "" : String(firstCategory),
      isCounted: item?.is_counted ?? true,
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
      category: required(values.category, "Choose a category"),
      description: required(values.description, "Add a short description"),
      // Classes from before learning outcomes were required still get assessments
      outcome: values.outcome === null && learningOutcomes.length > 0 ? "Choose a learning outcome" : undefined,
    }),
    send: async (values) => {
      await changes.send({
        title: values.title.trim(),
        type: values.type,
        date_given: values.date,
        max_score: Number(values.maxScore),
        category_id: Number(values.category),
        is_counted: values.isCounted,
        description: values.description.trim(),
        learning_outcome_ids: values.outcome === null ? [] : [values.outcome],
      });
    },
  });
  const { values, field, errors } = form;

  const category = categories.find(({ id }) => String(id) === values.category);
  const hasOtherExam = values.type === "Exam" && values.isCounted && category && examsIn(others.filter(({ category_id }) => category_id === category.id)).length > 0;

  return (
    <>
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
          <SelectField
            label="Category"
            placeholder="Choose a category"
            options={categories.map(({ id, name, weight }) => ({ value: String(id), label: `${name} (${percent(weight)})` }))}
            {...field("category")}
          />
        </div>
        {hasOtherExam && (
          <p role="status" className="rounded-xl bg-ground px-4 py-3 text-ink-soft">
            {category.name} already has an exam. If they need different weights, give each exam its own category.
          </p>
        )}
        <label className="flex min-h-11 cursor-pointer items-start gap-3">
          <input type="checkbox" checked={values.isCounted} onChange={(e) => form.set("isCounted", e.target.checked)} className="mt-0.5 size-5 shrink-0 accent-maroon" />
          <span>
            <span className="block font-semibold">Count it in the grade</span>
            <span className="block text-sm text-ink-soft">Turn this off for practice work. It then affects no grade and no outcome.</span>
          </span>
        </label>
        {item?.is_counted && values.isCounted && values.maxScore !== String(item.max_score) && (
          <p role="status" className="rounded-xl bg-warn-tint px-4 py-3 text-warn">
            Every student's percentage and {finalGrade} will be recalculated with the new highest score.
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
      {changes.dialog}
    </>
  );
}
