import { Plus, X } from "lucide-react";
import { useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button, { IconButton } from "../../components/ui/Button";
import { FormError, SelectField, TextField } from "../../components/ui/Field";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { classFromParams, classUrl, SEMESTERS } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { required, useForm } from "../../lib/useForm";

function Section({ title, text, children }) {
  return (
    <section className="grid gap-x-12 gap-y-5 border-t border-line py-8 md:grid-cols-[15rem_minmax(0,1fr)]">
      <div>
        <h2 className="text-xl font-bold">{title}</h2>
        <p className="mt-1 text-ink-soft">{text}</p>
      </div>
      <div className="space-y-5">{children}</div>
    </section>
  );
}

function validate(values) {
  const errors = {
    subjectName: required(values.subjectName, "Enter the subject name"),
    subjectCode: required(values.subjectCode, "Enter the subject code"),
    sectionCode: required(values.sectionCode, "Enter the section"),
  };
  values.outcomes.forEach((text, index) => {
    errors[`outcome${index}`] = required(text, "Describe this outcome");
  });
  return errors;
}

/** `original` is the class being edited, or null for a new one. */
function ClassForm({ original, details, years }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  const savedCount = details?.learning_outcomes.length ?? 0;

  const form = useForm({
    initial: {
      subjectName: details?.subject_name ?? "",
      subjectCode: original?.subject_code ?? "",
      sectionCode: original?.section_code ?? "",
      year: original?.academic_year ?? years[0],
      semester: original?.semester ?? SEMESTERS[0],
      outcomes: details?.learning_outcomes ?? ["", "", "", ""],
    },
    validate,
    send: async (values) => {
      const saved = {
        academic_year: values.year,
        semester: values.semester,
        section_code: values.sectionCode.trim(),
        subject_code: values.subjectCode.trim(),
      };
      const body = {
        academicYearValue: saved.academic_year,
        semesterValue: String(SEMESTERS.indexOf(values.semester) + 1),
        sectionCodeValue: saved.section_code,
        subjectCodeValue: saved.subject_code,
        subjectNameValue: values.subjectName.trim(),
        learningOutcomeValues: values.outcomes.map((text) => text.trim()),
      };
      try {
        if (original) await api.put("/api/section", { ...original, ...body });
        else await api.post("/api/section", body);
      } catch (error) {
        if (error.status !== 500) throw error;
        throw new Error("The class could not be saved. This term may not be open yet. Try another year or semester.");
      }
      classes.reload();
      toast.success(original ? "Class saved" : "Class created");
      navigate(classUrl(saved, "overview"), { replace: Boolean(original) });
    },
  });
  const { values, set, field, errors } = form;

  const setOutcome = (index, text) => {
    set("outcomes", values.outcomes.map((old, i) => (i === index ? text : old)));
    set(`outcome${index}`, undefined);
  };

  return (
    <form {...form.formProps} className="mt-8">
      <Section title="Subject" text="Shown on the class card and in reports.">
        <TextField label="Subject name" maxLength={128} autoFocus={!original} {...field("subjectName")} />
        <div className="grid gap-5 sm:grid-cols-2">
          <TextField label="Subject code" maxLength={10} hint="For example, CCC101" {...field("subjectCode")} />
          <TextField label="Section" maxLength={20} hint="For example, CS1A" {...field("sectionCode")} />
        </div>
      </Section>
      <Section title="Term" text="When the class is offered.">
        <div className="grid gap-5 sm:grid-cols-2">
          <SelectField label="Academic year" options={years} {...field("year")} />
          <SelectField label="Semester" options={SEMESTERS} {...field("semester")} />
        </div>
      </Section>
      <Section title="Learning outcomes" text="Each assessment is linked to one of these.">
        <ol className="space-y-5">
          {values.outcomes.map((text, index) => (
            <li key={index} className="flex items-start gap-2">
              <TextField
                label={`Learning outcome ${index + 1}`}
                value={text}
                error={errors[`outcome${index}`]}
                onChange={(value) => setOutcome(index, value)}
                className="flex-1"
              />
              {/* Saved outcomes cannot be removed, because assessments may use them */}
              {values.outcomes.length > 1 && index >= savedCount && (
                <IconButton
                  icon={X}
                  label={`Remove learning outcome ${index + 1}`}
                  className="mt-8"
                  onClick={() => {
                    set("outcomes", values.outcomes.filter((_, i) => i !== index));
                    values.outcomes.forEach((_, i) => set(`outcome${i}`, undefined));
                  }}
                />
              )}
            </li>
          ))}
        </ol>
        <Button icon={Plus} onClick={() => set("outcomes", [...values.outcomes, ""])}>Add outcome</Button>
      </Section>

      <FormError message={form.sendError} />
      <div className="sticky bottom-0 -mx-5 flex justify-end gap-3 border-t border-line bg-sheet px-5 py-4 sm:-mx-10 sm:px-10">
        <Button onClick={() => navigate(-1)}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={form.isSending}>
          {form.isSending ? "Saving…" : original ? "Save changes" : "Create class"}
        </Button>
      </div>
    </form>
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
    <div className="mx-auto max-w-5xl px-5 pt-8 sm:px-10 sm:pt-12">
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {original && <p className="mt-2 text-lg text-ink-soft">{original.subject_code}, section {original.section_code}</p>}
      {isLoading && <div className="mt-10 space-y-4"><Skeleton count={5} className="h-16" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data && <ClassForm key={key} original={original} {...data} />}
    </div>
  );
}
