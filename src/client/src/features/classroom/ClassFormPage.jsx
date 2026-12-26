import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import { isAdmin } from "../../app/user";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { SelectField, TextField } from "../../components/ui/Field";
import OutcomeFields from "../../components/ui/OutcomeFields";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import Notice from "../../components/ui/Notice";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { classFromParams, classUrl, currentTerm, SEMESTERS } from "../../lib/classes";
import { outcomeActions } from "../../lib/outcomeFields";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";
import YearNotice from "../admin/YearNotice";
import RestoreDialog from "./RestoreDialog";

function validate(values, canSkipOutcomes) {
  const errors = {
    subjectName: required(values.subjectName, "Enter the subject name"),
    subjectCode: required(values.subjectCode, "Enter the subject code"),
    sectionCode: required(values.sectionCode, "Enter the section"),
    year: required(values.year, "No school year is open yet"),
  };
  // A class from before outcomes were required can still be renamed without adding one
  if (canSkipOutcomes && values.outcomes.every((text) => text.trim() === "")) return errors;
  values.outcomes.forEach((text, index) => {
    errors[`outcome${index}`] = required(text, "Describe this outcome");
  });
  return errors;
}

/** `original` is the class being edited, or null for a new one. */
function ClassForm({ original, details, years, currentYear }) {
  const navigate = useNavigate();
  const { user, classes } = useSession();
  // Flask compares these with the database, in case they changed in another tab
  const [saved, setSaved] = useState(details?.learning_outcomes ?? []);
  const [deleting, setDeleting] = useState(null); // the position of a saved outcome
  const [deleted, setDeleted] = useState(null); // a deleted class with the same codes and term
  const now = currentTerm();
  const needsSetup = original !== null && saved.length === 0;

  const form = useForm({
    initial: {
      subjectName: details?.subject_name ?? "",
      subjectCode: original?.subject_code ?? "",
      sectionCode: original?.section_code ?? "",
      year: original?.academic_year ?? (years.includes(currentYear) ? currentYear : years[0] ?? ""),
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
        if (error.code === "deleted_class") {
          if (!original) setDeleted(section);
          throw new FieldError("sectionCode", error.message);
        }
        if (error.code === "term_closed") throw new FieldError("semester", error.message);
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
  const { values, field, errors } = form;
  const outcomes = outcomeActions(form);

  const deleteOutcome = async () => {
    await api.delete("/api/section/learning_outcomes", { ...original, code: deleting + 1, description: saved[deleting] });
    const without = saved.filter((_, i) => i !== deleting);
    setSaved(without);
    form.markSaved((before) => ({ ...before, outcomes: without }));
    outcomes.remove(deleting);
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
        {!original && !years.includes(currentYear) && (isAdmin(user)
          ? <YearNotice year={currentYear} hasLink />
          : <Notice title={`The school year ${currentYear} is not open yet.`}>Contact an administrator to add it.</Notice>)}
        <div className="grid gap-5 sm:grid-cols-2">
          <SelectField label="Academic year" options={years} {...field("year")} />
          <SelectField label="Semester" options={SEMESTERS} {...field("semester")} />
        </div>
      </FormSection>
      <FormSection title="Learning outcomes" text="Each assessment is linked to one of these.">
        <OutcomeFields
          outcomes={values.outcomes}
          label={(index) => `Learning outcome ${index + 1}`}
          errors={errors}
          onChange={outcomes.change}
          canRemove={(index) => values.outcomes.length > 1 && !(index < saved.length && saved.length === 1)}
          onRemove={(index) => (index < saved.length ? setDeleting(index) : outcomes.remove(index))}
          onAdd={outcomes.add}
          note={
            (values.outcomes.length === 1 || saved.length === 1) &&
            (needsSetup ? "Add at least one learning outcome to finish the setup." : `A class needs at least one learning outcome${saved.length === 1 ? ", so the only saved one can't be deleted" : ""}.`)
          }
        />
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
      {deleted && <RestoreDialog item={deleted} onRestored={guard.allow} onClose={() => setDeleted(null)} />}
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
    const [{ academic_years, current_year }, details] = await Promise.all([
      api.get("/api/section/academic_years"),
      original ? api.get("/api/section/details", original) : null,
    ]);
    return { years: academic_years, currentYear: current_year, details };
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
