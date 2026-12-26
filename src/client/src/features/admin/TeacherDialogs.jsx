import { toast } from "sonner";
import { api } from "../../api/client";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { SCHOOL_DOMAIN, isSchoolEmail } from "../../lib/schoolEmail";
import { useForm } from "../../lib/useForm";

function DetailFields({ field }) {
  return (
    <>
      <TextField label="Faculty ID" hint="Optional" maxLength={10} autoComplete="off" {...field("faculty_id")} />
      <TextField label="Department" hint="Optional" maxLength={100} {...field("department")} />
    </>
  );
}

export function AddTeacherDialog({ onSaved, onClose }) {
  const form = useForm({
    initial: { email: "", faculty_id: "", department: "" },
    validate: ({ email }) => ({ email: isSchoolEmail(email) ? undefined : `Enter an email that ends in @${SCHOOL_DOMAIN}` }),
    send: async (values) => {
      const { user } = await api.post("/api/admin/users", { ...values, email: values.email.trim() });
      toast.success(`${user.email} can sign in now`);
      onSaved();
    },
  });
  return (
    <FormDialog
      title="Add teacher"
      description="They are approved right away and can sign in with this Google account."
      form={form}
      submitLabel="Add teacher"
      sendingLabel="Adding…"
      onClose={onClose}
    >
      <TextField label="Email" type="email" autoComplete="off" {...form.field("email")} />
      <DetailFields field={form.field} />
    </FormDialog>
  );
}

export function TeacherDetailsDialog({ person, onSaved, onClose }) {
  const form = useForm({
    initial: { faculty_id: person.faculty_id ?? "", department: person.department ?? "" },
    validate: () => ({}),
    send: async (values) => {
      await api.put(`/api/admin/users/${person.id}/details`, values);
      toast.success("Details saved");
      onSaved();
    },
  });
  return (
    <FormDialog title="Edit details" description={person.name ?? person.email} form={form} submitLabel="Save details" sendingLabel="Saving…" onClose={onClose}>
      <DetailFields field={form.field} />
    </FormDialog>
  );
}
