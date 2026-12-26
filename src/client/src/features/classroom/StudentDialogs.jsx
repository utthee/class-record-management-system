import { toast } from "sonner";
import { api } from "../../api/client";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import FormDialog from "../../components/ui/FormDialog";
import { cleanStudent, studentErrors, studentValues } from "../../lib/students";
import { useForm } from "../../lib/useForm";
import StudentFields from "./StudentFields";

const DETAILS = [
  ["Student ID", "student_id"],
  ["Program", "program_code"],
  ["Year level", "year_level"],
  ["Email", "email"],
];

/** Shown instead of the form when another teacher also has this student. */
export function LockedStudentDialog({ student, onClose }) {
  return (
    <Dialog
      open
      onClose={onClose}
      title={`${student.first_name} ${student.last_name}`}
      description="You can't edit these details because this student is also in another teacher's class. A change here would affect that class too."
      footer={<Button onClick={onClose}>Close</Button>}
    >
      <dl className="mt-5 grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        {DETAILS.map(([label, name]) => (
          <div key={name} className="contents">
            <dt className="text-ink-soft">{label}</dt>
            <dd className="font-medium break-words">{student[name] || "Not set"}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-5">If something is wrong, ask an administrator to correct it.</p>
    </Dialog>
  );
}

export function EditStudentDialog({ student, onSaved, onClose }) {
  const form = useForm({
    initial: studentValues(student),
    validate: studentErrors,
    send: async (values) => {
      await api.post("/api/edit/student", { ...cleanStudent(values), originalId: student.student_id });
      toast.success("Student details saved");
      onSaved();
    },
  });
  return (
    <FormDialog
      title="Edit student"
      description="These details are used in every class of yours that this student is in."
      form={form}
      submitLabel="Save changes"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <StudentFields field={form.field} />
    </FormDialog>
  );
}
