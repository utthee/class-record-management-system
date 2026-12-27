import { ArrowDown } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import Dialog from "../../../components/ui/Dialog";
import { FormError } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import { SCHOOL_DOMAIN, isSchoolEmail } from "../../../lib/schoolEmail";
import { cleanStudent, studentErrors, studentValues } from "../../../lib/students";
import { useForm } from "../../../lib/useForm";
import StudentFields from "../../students/StudentFields";

function ConfirmEmail({ from, to, isSaving, error, onConfirm, onBack }) {
  return (
    <Dialog
      open
      onClose={onBack}
      title="Change where grades are sent?"
      description="Future grade emails for this student go to the new address. Their teachers will see that it changed."
      footer={
        <>
          <Button onClick={onBack}>Go back</Button>
          <Button variant="primary" disabled={isSaving} onClick={onConfirm}>{isSaving ? "Saving…" : "Yes, change the email"}</Button>
        </>
      }
    >
      <dl className="mt-5 rounded-2xl border border-line px-5 py-4">
        <dt className="text-ink-soft">Old address</dt>
        <dd className="font-semibold break-all">{from}</dd>
        <ArrowDown size={20} aria-hidden="true" className="my-2 text-ink-soft" />
        <dt className="text-ink-soft">New address</dt>
        <dd className="text-lg font-bold break-all">{to}</dd>
      </dl>
      {!isSchoolEmail(to) && (
        <p className="mt-4 rounded-xl bg-warn-tint px-4 py-3 font-semibold text-warn">
          The new address is not a school email (@{SCHOOL_DOMAIN}). Make sure that it belongs to the student.
        </p>
      )}
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}

export default function CorrectStudentDialog({ student, onSaved, onClose }) {
  const [pending, setPending] = useState(null); // details that wait for the email to be confirmed
  const [isSaving, setIsSaving] = useState(false);
  const [confirmError, setConfirmError] = useState("");

  const save = async (details, confirm_email) => {
    await api.put(`/api/admin/students/${student.id}`, { ...details, confirm_email });
    toast.success("Student details saved");
    onSaved();
  };
  const form = useForm({
    initial: studentValues(student),
    validate: studentErrors,
    send: async (values) => {
      const details = cleanStudent(values);
      if (details.email === student.email) await save(details);
      else setPending(details);
    },
  });

  const confirm = async () => {
    setIsSaving(true);
    setConfirmError("");
    try {
      await save(pending, { from: student.email, to: pending.email });
    } catch (error) {
      setConfirmError(error.message);
      setIsSaving(false);
    }
  };

  if (pending) {
    return (
      <ConfirmEmail
        from={student.email}
        to={pending.email}
        isSaving={isSaving}
        error={confirmError}
        onConfirm={confirm}
        onBack={() => {
          setPending(null);
          setConfirmError("");
        }}
      />
    );
  }
  return (
    <FormDialog
      title="Correct student"
      description={student.teachers ? `This changes the student in the classes of ${student.teachers.join(" and ")}.` : `${student.added_by} added this student. The change is used in every class.`}
      form={form}
      submitLabel="Save changes"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <StudentFields field={form.field} />
    </FormDialog>
  );
}
