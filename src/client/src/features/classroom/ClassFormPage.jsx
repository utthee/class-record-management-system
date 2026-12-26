import { Plus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import Button, { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { SelectField, TextArea, TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { classFromParams, classUrl, currentTerm, SEMESTERS } from "../../lib/classes";
import { useAddedFocus } from "../../lib/useAddedFocus";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";

function validate(values, canSkipOutcomes) {
  const errors = {
    subjectName: required(values.subjectName, "Enter the subject name"),
    subjectCode: required(values.subjectCode, "Enter the subject code"),
    sectionCode: required(values.sectionCode, "Enter the section"),
  };
  // A class from before outcomes were required can still be renamed without adding one
  if (canSkipOutcomes && values.outcomes.every((text) => text.trim() === "")) return errors;
  values.outcomes.forEach((text, index) => {
    errors[`outcome${index}`] = required(text, "Describe this outcome");
  });
  return errors;
}

/** `original` is the class being edited, or null for a new one. */
function ClassForm({ original, details, years }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  // Flask compares these with the database, in case they changed in another tab
  const [saved, setSaved] = useState(details?.learning_outcomes ?? []);
  const [deleting, setDeleting] = useState(null); // the position of a saved outcome
  const now = currentTerm();
  const needsSetup = original !== null && saved.length === 0;

  const form = useForm({
    initial: {
      subjectName: details?.subject_name ?? "",
      subjectCode: original?.subject_code ?? "",
      sectionCode: original?.section_code ?? "",
      year: original?.academic_year ?? (years.includes(now.academic_year) ? now.academic_year : years[0]),
      semester: original?.semester ?? now.semester,
      outcomes: saved.length > 0 ? saved : [""],
    },
    draftKey: original ? classUrl(original, "edit") : "class",
    validate: (values) => validate(values, needsSetup),
    send: async (values) => {
      const section = {
        academic_year: values.year,
        semester: values.semester,
        section_code: values.sectionCode.trim(),
        subject_code: values.subjectCode.trim(),
      };
      const body = {
        academicYearValue: section.academic_year,
        semesterValue: String(SEMESTERS.indexOf(values.semester) + 1),
        sectionCodeValue: section.section_code,
        subjectCodeValue: section.subject_code,
        subjectNameValue: values.subjectName.trim(),
        learningOutcomeValues: values.outcomes.map((text) => text.trim()),
      };
      try {
        if (original) await api.put("/api/section", { ...original, ...body, savedOutcomes: saved });
        else await api.post("/api/section", body);
      } catch (error) {
        if (error.status === 500) throw new FieldError("semester", "The class could not be saved. This term may not be open yet. Try another year or semester.");
        if (error.status === 409 && error.message.endsWith("already exists!")) throw new FieldError("sectionCode", error.message);
        throw error;
      }
      guard.allow();
      classes.reload();
      toast.success(original ? "Class saved" : "Class created");
      navigate(classUrl(section, "overview"), { replace: true });
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  const { values, set, field, errors } = form;
  const { listRef, addRef } = useAddedFocus(values.outcomes.length);

  const setOutcome = (index, text) => {
    set("outcomes", values.outcomes.map((old, i) => (i === index ? text : old)));
    set(`outcome${index}`, undefined);
  };
  const removeOutcome = (index) => {
    set("outcomes", values.outcomes.filter((_, i) => i !== index));
    values.outcomes.forEach((_, i) => set(`outcome${i}`, undefined));
  };
  const deleteOutcome = async () => {
    await api.delete("/api/section/learning_outcomes", { ...original, code: deleting + 1, description: saved[deleting] });
    const without = saved.filter((_, i) => i !== deleting);
    setSaved(without);
    form.markSaved((before) => ({ ...before, outcomes: without }));
    removeOutcome(deleting);
    setDeleting(null);
    toast.success("Learning outcome deleted");
  };

  return (
    <FormBody form={form} submitLabel={original ? "Save changes" : "Create class"} cancelTo={original ? classUrl(original, "overview") : "/dashboard"}>
      <FormSection title="Subject" text="Shown on the class card and in reports.">
        <TextField label="Subject name" maxLength={128} autoFocus={!original} {...field("subjectName")} />
        <div className="grid gap-5 sm:grid-cols-2">
          <TextField label="Subject code" maxLength={10} hint="For example, CCC101" {...field("subjectCode")} />
          <TextField label="Section" maxLength={20} hint="For example, CS1A" {...field("sectionCode")} />
        </div>
      </FormSection>
      <FormSection title="Term" text="When the class is offered.">
        <div className="grid gap-5 sm:grid-cols-2">
          <SelectField label="Academic year" options={years} {...field("year")} />
          <SelectField label="Semester" options={SEMESTERS} {...field("semester")} />
        </div>
      </FormSection>
      <FormSection title="Learning outcomes" text="Each assessment is linked to one of these.">
        <ol ref={listRef} className="space-y-5">
          {values.outcomes.map((text, index) => (
            <li key={index} className="flex items-start gap-2">
              <TextArea
                label={`Learning outcome ${index + 1}`}
                value={text}
                error={errors[`outcome${index}`]}
                onChange={(value) => setOutcome(index, value)}
                className="flex-1"
              />
              {values.outcomes.length > 1 && !(index < saved.length && saved.length === 1) && (
                <IconButton
                  icon={X}
                  label={`Remove learning outcome ${index + 1}`}
                  className="mt-8"
                  onClick={() => (index < saved.length ? setDeleting(index) : removeOutcome(index))}
                />
              )}
            </li>
          ))}
        </ol>
        {(values.outcomes.length === 1 || saved.length === 1) && (
          <p className="text-ink-soft">
            {needsSetup ? "Add at least one learning outcome to finish the setup." : `A class needs at least one learning outcome${saved.length === 1 ? ", so the only saved one can't be deleted" : ""}.`}
          </p>
        )}
        <Button ref={addRef} icon={Plus} onClick={() => set("outcomes", [...values.outcomes, ""])}>Add outcome</Button>
      </FormSection>
      {deleting !== null && (
        <ConfirmDialog
          title={`Delete learning outcome ${deleting + 1}?`}
          description={`“${saved[deleting]}” and its links to program outcomes are deleted right away. The ones after it move up a number.`}
          confirmLabel="Delete outcome"
          workingLabel="Deleting…"
          onConfirm={deleteOutcome}
          onClose={() => setDeleting(null)}
        />
      )}
      {guard.dialog}
    </FormBody>
  );
}

export default function ClassFormPage() {
  const params = useParams();
  const original = params.year ? classFromParams(params) : null;
  const key = original ? classUrl(original, "edit") : "new";
  const title = original ? "Edit class" : "New class";
  const { data, error, isLoading, reload } = useApi(key, async () => {
    const [{ academic_years }, details] = await Promise.all([
      api.get("/api/section/academic_years"),
      original ? api.get("/api/section/details", original) : null,
    ]);
    return { years: academic_years, details };
  });

  useEffect(() => {
    document.title = `${title} | Class Record System`;
  }, [title]);

  return (
    <FormPage title={title} subtitle={original && `${original.subject_code}, section ${original.section_code}`}>
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={5} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && <ClassForm key={key} original={original} {...data} />}
    </FormPage>
  );
}
