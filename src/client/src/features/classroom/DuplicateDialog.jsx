import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { classUrl, sectionOf, SEMESTERS } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";
import RestoreDialog from "./RestoreDialog";

/** Copies a class into another section or term. Students and scores are not copied. */
export default function DuplicateDialog({ item, onClose }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  const { data: years } = useApi("years", async () => (await api.get("/api/section/academic_years")).academic_years);

  const { data: scale } = useApi(classUrl(item, "scale"), async () => (await api.get("/api/section/details", sectionOf(item))).grading_scale);
  const [deleted, setDeleted] = useState(null); // a deleted class with the same codes and term

  const form = useForm({
    initial: { section: item.section_code, year: item.academic_year, semester: item.semester, withAssessments: true },
    validate: ({ section, year, semester }) => {
      const isSame = section.trim() === item.section_code && year === item.academic_year && semester === item.semester;
      return { section: required(section, "Enter the new section") ?? (isSame ? "Change the section or the term" : undefined) };
    },
    send: async ({ section, year, semester, withAssessments }) => {
      const copy = { academic_year: year, semester, section_code: section.trim(), subject_code: item.subject_code };
      try {
        await api.post("/api/section/duplicate", {
          ...sectionOf(item), new_section_code: copy.section_code, new_academic_year: year, new_semester: semester, include_asmts: withAssessments,
        });
      } catch (error) {
        if (error.code === "deleted_class") return setDeleted(copy);
        if (error.status === 500) throw new FieldError("semester", "The class could not be duplicated. This term may not be open yet. Try another year or semester.");
        throw error.status === 409 && error.message.endsWith("already exists!") ? new FieldError("section", error.message) : error;
      }
      classes.reload();
      toast.success("Class duplicated");
      onClose();
      navigate(classUrl(copy, "overview"));
    },
  });

  if (deleted) return <RestoreDialog item={deleted} onRestored={onClose} onClose={() => setDeleted(null)} />;
  return (
    <FormDialog
      title={`Duplicate ${item.subject_code} ${item.section_code}`}
      description="Copies the subject, its grading scale, and its learning outcomes with their links to program outcomes. Students and scores are not copied."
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
