import { toast } from "sonner";
import { api } from "../../api/client";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { classApi } from "../../lib/classes";
import { useForm } from "../../lib/useForm";

/** The date that a student joined this class late. Empty is from the start, which everybody has at first. */
export default function JoinedOnDialog({ classInfo, student, onSaved, onClose }) {
  const name = `${student.first_name} ${student.last_name}`;
  const form = useForm({
    initial: { joined_on: student.joined_on ?? "" },
    validate: () => ({}),
    send: async ({ joined_on }) => {
      await api.put(classApi(classInfo, `enrollments/${student.enrollment_id}`), { joined_on: joined_on || null });
      toast.success(joined_on ? "Joining date saved" : `${name} is there from the start`);
      onSaved();
    },
  });
  return (
    <FormDialog
      title={`When did ${name} join?`}
      description="Only for a student who joined the class late. Class days before this date are not waiting for a mark. Marks that are already there stay and count."
      form={form}
      submitLabel="Save date"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Joined on" type="date" hint="Leave it empty if the student was there from the start." {...form.field("joined_on")} />
    </FormDialog>
  );
}
