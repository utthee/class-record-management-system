import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { classApi, classUrl, SEMESTERS } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";
import RestoreClassDialog from "./RestoreClassDialog";

/** Copies a class into another section or term. Students, scores and attendance are not copied. */
export default function DuplicateClassDialog({ item, onClose }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  const { data: years } = useApi("years", async () => (await api.get("/api/school_years")).academic_years);

  const { data: scale } = useApi(classUrl(item, "scale"), async () => (await api.get(classApi(item))).grading_scale);
  const [deleted, setDeleted] = useState(null); // a deleted class with the same course, section and term

  const form = useForm({
    initial: { section: item.section_code, year: item.academic_year, semester: item.semester, withAssessments: true },
    validate: ({ section, year, semester }) => {
      const isSame = section.trim() === item.section_code && year === item.academic_year && semester === item.semester;
      return { section: required(section, "Enter the new section") ?? (isSame ? "Change the section or the term" : undefined) };
    },
    send: async ({ section, year, semester, withAssessments }) => {
      let copy;
      try {
        copy = await api.post(classApi(item, "duplicate"), {
          section_code: section.trim(), academic_year: year, semester, include_assessments: withAssessments,
        });
      } catch (error) {
        if (error.code === "deleted_class") return setDeleted(error.data.class);
        if (error.code === "term_closed") throw new FieldError("semester", error.message);
        throw error.code === "class_exists" ? new FieldError("section", error.message) : error;
      }
      classes.reload();
      toast.success("Class duplicated");
      onClose();
      navigate(classUrl(copy, "overview"));
    },
  });

  if (deleted) return <RestoreClassDialog item={deleted} onRestored={onClose} onClose={() => setDeleted(null)} />;
  return (
    <FormDialog
      title={`Duplicate ${item.course_code} ${item.section_code}`}
      description="Copies the course, the grading scale, the grade categories, the attendance settings, and its learning outcomes with their links to program outcomes. Students, scores and attendance are not copied."
      form={form}
      submitLabel="Duplicate class"
      sendingLabel="Duplicating…"
      onClose={onClose}
    >
      <TextField label="New section" maxLength={20} {...form.field("section")} />
      <div className="grid gap-5 sm:grid-cols-2">
        <SelectField label="Academic year" options={years ?? [item.academic_year]} {...form.field("year")} />
        <SelectField label="Semester" options={SEMESTERS} {...form.field("semester")} />
      </div>
      {scale && !scale.can_change && scale.status !== "default" && (
        <p className="rounded-xl bg-warn-tint px-4 py-3 text-warn">Custom grading scales are turned off, so the copy uses the school default instead of the scale of this class.</p>
      )}
      <label className="flex min-h-11 items-center gap-3 font-medium">
        <input
          type="checkbox"
          checked={form.values.withAssessments}
          onChange={(e) => form.set("withAssessments", e.target.checked)}
          className="size-5 accent-maroon"
        />
        Copy the assessments too
      </label>
    </FormDialog>
  );
}
