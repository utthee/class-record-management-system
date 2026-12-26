import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { SelectField, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { classUrl, SEMESTERS } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { required, useForm } from "../../lib/useForm";

/** Copies a class into another section or term. Students and scores are not copied. */
export default function DuplicateDialog({ item, onClose }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  const { data: years } = useApi("years", async () => (await api.get("/api/section/academic_years")).academic_years);

  const form = useForm({
    initial: { section: item.section_code, year: item.academic_year, semester: item.semester, withAssessments: true },
    validate: ({ section, year, semester }) => {
      const isSame = section.trim() === item.section_code && year === item.academic_year && semester === item.semester;
      return { section: required(section, "Enter the new section") ?? (isSame ? "Change the section or the term" : undefined) };
    },
    send: async ({ section, year, semester, withAssessments }) => {
      if ([item.section_code, item.subject_code].some((code) => code.includes("/"))) {
        throw new Error("Classes with a / in their code can't be duplicated. Create a new class instead.");
      }
      const copy = { academic_year: year, semester, section_code: section.trim(), subject_code: item.subject_code };
      const address = [item.academic_year, item.semester, item.section_code, item.subject_code].map(encodeURIComponent).join("/");
      try {
        await api.post(`/api/section/${address}/duplicate`, { ...copy, include_asmts: withAssessments });
      } catch (error) {
        if (error.status !== 500) throw error;
        throw new Error("The class could not be duplicated. This term may not be open yet. Try another year or semester.");
      }
      classes.reload();
      toast.success("Class duplicated");
      onClose();
      navigate(classUrl(copy, "overview"));
    },
  });

  return (
    <FormDialog
      title={`Duplicate ${item.subject_code} ${item.section_code}`}
      description="Copies the subject, its learning outcomes and their links to program outcomes. Students and scores are not copied."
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
