import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { useLeaveGuard } from "../../app/useLeaveGuard";
import { isAdmin } from "../../app/user";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { SelectField, TextField } from "../../components/ui/Field";
import { FormBody, FormPage, FormSection } from "../../components/ui/FormPage";
import Notice from "../../components/ui/Notice";
import OutcomeFields from "../../components/ui/OutcomeFields";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { pageTitle } from "../../lib/app.js";
import { classApi, classUrl, currentTerm, readId, SEMESTERS } from "../../lib/classes";
import { courseBody, courseErrors } from "../../lib/courses";
import { outcomeActions } from "../../lib/outcomeActions";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";
import SchoolYearNotice from "../admin/settings/SchoolYearNotice";
import CoursePicker from "./CoursePicker";
import RestoreClassDialog from "./RestoreClassDialog";

function validate(values, courses, canSkipOutcomes) {
  const errors = {
    ...courseErrors(values, courses),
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
function ClassForm({ original, courses, years, currentYear }) {
  const navigate = useNavigate();
  const { user, classes } = useSession();
  // Flask compares these with the database, in case they changed in another tab
  const [saved, setSaved] = useState(original?.learning_outcomes ?? []);
  const [deleting, setDeleting] = useState(null); // a saved outcome
  const [deleted, setDeleted] = useState(null); // a deleted class with the same course, section and term
  const now = currentTerm();
  const needsSetup = original !== null && saved.length === 0;
  const savedTexts = saved.map(({ description }) => description);
  const course = courses.find(({ id }) => id === original?.course_id);

  const form = useForm({
    initial: {
      courseId: original?.course_id ?? null,
      isNewCourse: false,
      courseCode: "",
      // Only a class with another name than its course has one here
      courseName: original && original.course_name !== course?.name ? original.course_name : "",
      sectionCode: original?.section_code ?? "",
      year: original?.academic_year ?? (years.includes(currentYear) ? currentYear : years[0] ?? ""),
      semester: original?.semester ?? now.semester,
      outcomes: saved.length > 0 ? savedTexts : [""],
    },
    draftKey: original ? classUrl(original, "edit") : "class",
    validate: (values) => validate(values, courses, needsSetup),
    send: async (values) => {
      const body = {
        ...courseBody(values),
        section_code: values.sectionCode.trim(),
        academic_year: values.year,
        semester: values.semester,
        learning_outcomes: values.outcomes.map((text) => text.trim()),
      };
      let id = original?.id;
      try {
        if (original) await api.put(classApi(original), { ...body, saved_outcomes: savedTexts });
        else ({ id } = await api.post("/api/classes", body));
      } catch (error) {
        if (error.code === "deleted_class") {
          if (!original) setDeleted(error.data.class);
          throw new FieldError("sectionCode", error.message);
        }
        if (error.code === "term_closed") throw new FieldError("semester", error.message);
        if (error.code === "class_exists") throw new FieldError("sectionCode", error.message);
        if (error.code === "course_exists") throw new FieldError("courseCode", `${error.message} Refresh the page if it is not there yet.`);
        throw error;
      }
      guard.allow();
      classes.reload();
      toast.success(original ? "Class saved" : "Class created");
      navigate(classUrl({ id }, "overview"), { replace: true });
    },
  });
  const guard = useLeaveGuard(form.isDirty);
  const { values, field, errors } = form;
  const outcomes = outcomeActions(form);

  const deleteOutcome = async () => {
    await api.delete(classApi(original, `learning_outcomes/${saved[deleting].id}`));
    const without = saved.filter((_, i) => i !== deleting);
    setSaved(without);
    form.markSaved((before) => ({ ...before, outcomes: without.map(({ description }) => description) }));
    outcomes.remove(deleting);
    setDeleting(null);
    toast.success("Learning outcome deleted");
  };

  /** A new class starts with the default outcomes of its course, unless something was typed already. */
  const [filledFrom, setFilledFrom] = useState(null);
  const chooseCourse = ({ code, learning_outcomes }) => {
    const isUntouched = values.outcomes.every((text) => text.trim() === "") || filledFrom?.outcomes === values.outcomes;
    if (original || !isUntouched) return;
    const next = learning_outcomes.length > 0 ? learning_outcomes : [""];
    form.set("outcomes", next);
    values.outcomes.forEach((_, index) => form.set(`outcome${index}`, undefined));
    setFilledFrom(learning_outcomes.length > 0 ? { code, outcomes: next } : null);
  };

  return (
    <FormBody form={form} submitLabel={original ? "Save changes" : "Create class"} cancelTo={original ? classUrl(original, "overview") : "/dashboard"}>
      <FormSection title="Course" text="Shown on the class card and in reports.">
        <CoursePicker courses={courses} form={form} canRename={original !== null} onChoose={chooseCourse} />
        <TextField label="Section" maxLength={20} hint="For example, CS1A" {...field("sectionCode")} />
      </FormSection>
      <FormSection title="Term" text="When the class is offered.">
        {!original && !years.includes(currentYear) && (isAdmin(user)
          ? <SchoolYearNotice year={currentYear} hasLink />
          : <Notice title={`The school year ${currentYear} is not open yet.`}>Contact an administrator to add it.</Notice>)}
        <div className="grid gap-5 sm:grid-cols-2">
          <SelectField label="Academic year" options={years} {...field("year")} />
          <SelectField label="Semester" options={SEMESTERS} {...field("semester")} />
        </div>
      </FormSection>
      <FormSection title="Learning outcomes" text="Each assessment is linked to one of these.">
        {filledFrom && filledFrom.outcomes === values.outcomes && <p role="status" className="text-ink-soft">These are the default outcomes of {filledFrom.code}. You can change them for this class.</p>}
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
          description={`“${saved[deleting].description}” and its links to program outcomes are deleted right away. The ones after it move up a number.`}
          confirmLabel="Delete outcome"
          workingLabel="Deleting…"
          onConfirm={deleteOutcome}
          onClose={() => setDeleting(null)}
        />
      )}
      {deleted && <RestoreClassDialog item={deleted} onRestored={guard.allow} onClose={() => setDeleted(null)} />}
      {guard.dialog}
    </FormBody>
  );
}

export default function ClassFormPage() {
  const { classId } = useParams();
  const isEdit = classId !== undefined;
  const id = readId(classId);
  const title = isEdit ? "Edit class" : "New class";
  const { data, error, isLoading, reload } = useApi(isEdit ? `class/${id}/edit` : "class/new", async () => {
    const [{ academic_years, current_year }, { courses }, original] = await Promise.all([
      api.get("/api/school_years"),
      api.get("/api/courses"),
      isEdit ? api.get(classApi({ id })) : null,
    ]);
    return { years: academic_years, currentYear: current_year, courses, original };
  });

  useEffect(() => {
    document.title = pageTitle(title);
  }, [title]);

  return (
    <FormPage title={title} subtitle={data?.original && `${data.original.course_code}, section ${data.original.section_code}`}>
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={5} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && <ClassForm key={id ?? "new"} {...data} />}
    </FormPage>
  );
}
