import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import { SelectField, TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import { readYear, TYPES } from "../../../lib/courses";
import { FieldError, required, useForm } from "../../../lib/useForm";
import { useDepartments } from "../settings/useDepartments";

/** Adds a course, or corrects `course`. `names` are the names that classes use for it. */
export function CourseDialog({ course, names = [], onSaved, onClose }) {
  const departments = useDepartments();
  const form = useForm({
    initial: { code: course?.code ?? "", name: course?.name ?? "", department: String(course?.department_id ?? ""), is_ge: course?.is_ge ?? false },
    validate: ({ code, name }) => ({ code: required(code, "Enter the course code"), name: required(name, "Enter the course name") }),
    send: async ({ code, name, department, is_ge }) => {
      const body = { code: code.trim(), name: name.trim(), department_id: department ? Number(department) : null, is_ge };
      let id;
      try {
        ({ id } = course ? await api.put(`/api/admin/courses/${course.id}`, body) : await api.post("/api/admin/courses", body));
      } catch (error) {
        throw error.message.startsWith("Another course") ? new FieldError("code", error.message) : error;
      }
      onSaved(id ?? course.id);
    },
  });
  const { values, set, field } = form;
  return (
    <FormDialog
      title={course ? `Edit ${course.code}` : "Add course"}
      description={course && "The change is shown in every class of this course. Scores and grades do not change."}
      form={form}
      submitLabel={course ? "Save course" : "Add course"}
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Course code" maxLength={10} hint="For example, CCC101" {...field("code")} />
      <div>
        <TextField label="Course name" maxLength={128} {...field("name")} />
        {names.length > 0 && (
          <div className="mt-3">
            <p className="text-sm text-ink-soft">Classes use these names. Choose the right one, or type another:</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {names.map((name) => <Button key={name} className="h-auto py-2 text-left whitespace-normal" onClick={() => set("name", name)}>{name}</Button>)}
            </div>
          </div>
        )}
      </div>
      <SelectField label="Department" hint="The department that offers it. A teacher from any department can teach it" options={[{ value: "", label: "Not chosen yet" }, ...departments]} {...field("department")} />
      <label className="flex cursor-pointer items-start gap-3">
        <input type="checkbox" checked={values.is_ge} onChange={(e) => set("is_ge", e.target.checked)} className="mt-0.5 size-6 shrink-0 accent-maroon" />
        <span><strong className="block font-semibold">General education (GE)</strong><span className="text-ink-soft">For the students of every program. Its classes show the GE outcomes.</span></span>
      </label>
    </FormDialog>
  );
}

/** Links a course to a program, or changes `link`. `suggested` is a program that Flask suggested. */
export function ProgramLinkDialog({ course, link, suggested, programs, onSaved, onClose }) {
  const form = useForm({
    initial: { program: suggested ? String(suggested.id) : "", type: link?.type ?? "", year: String(link?.curriculum_year ?? "") },
    validate: ({ program, type, year }) => ({
      program: link || program ? undefined : "Choose a program",
      type: type ? undefined : "Choose a type",
      year: readYear(year) ? undefined : "Enter a year, such as 2023",
    }),
    send: async ({ program, type, year }) => {
      const body = { type, curriculum_year: readYear(year) };
      const path = `/api/admin/courses/${course.id}/programs`;
      try {
        if (link) await api.put(`${path}/${link.id}`, body);
        else await api.post(path, { ...body, program_id: Number(program) });
      } catch (error) {
        throw error.message.startsWith("This program already has") ? new FieldError("year", error.message) : error;
      }
      onSaved(link ? "Link saved" : "Program linked");
    },
  });
  // Only a GE course can be GE in a program
  const types = TYPES.filter(({ value }) => value !== "ge" || course.is_ge);
  return (
    <FormDialog
      title={link ? `${course.code} in ${link.code}` : `Link ${course.code} to a program`}
      description="Classes of this course can then use the outcomes of this program."
      form={form}
      submitLabel={link ? "Save link" : "Link program"}
      sendingLabel="Saving…"
      onClose={onClose}
    >
      {!link && <SelectField label="Program" placeholder="Choose a program" options={programs.map(({ id, code, name }) => ({ value: String(id), label: name ? `${code}, ${name}` : `${code} (needs setup)` }))} {...form.field("program")} />}
      <SelectField label="Type" placeholder="Choose a type" options={types} {...form.field("type")} />
      <TextField label="Curriculum year" inputMode="numeric" maxLength={4} hint="The year in which this curriculum started, such as 2023" {...form.field("year")} />
    </FormDialog>
  );
}
