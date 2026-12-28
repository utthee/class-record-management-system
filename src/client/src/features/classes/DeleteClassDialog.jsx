import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { Skeleton } from "../../components/ui/States";
import { classApi, classUrl } from "../../lib/classes";
import { count } from "../../lib/count";
import { useApi } from "../../lib/useApi";
import { useForm } from "../../lib/useForm";
import { DELETED, restoreClass } from "./restoreClass";

export default function DeleteClassDialog({ item, onDeleted, onClose }) {
  const { classes } = useSession();
  const { data, error } = useApi(classUrl(item, "contents"), () => api.get(classApi(item, "contents")));
  const code = item.section_code.trim();

  const form = useForm({
    initial: { typed: "" },
    validate: ({ typed }) => ({ typed: typed.trim() === code ? undefined : `Type ${code} exactly, with the same capitals` }),
    send: async ({ typed }) => {
      await api.delete(classApi(item), { typed_section_code: typed });
      onDeleted?.();
      classes.reload();
      toast.success("Class deleted", {
        id: DELETED,
        duration: 10000,
        action: { label: "Undo", onClick: () => restoreClass(item, classes).catch((e) => toast.error(e.message)) },
      });
      onClose();
    },
  });

  return (
    <FormDialog
      title={`Delete ${item.course_code} ${item.section_code}?`}
      description="It moves to Deleted classes. Nothing in it is lost, and you can restore it at any time."
      form={form}
      submitLabel="Delete class"
      sendingLabel="Deleting…"
      onClose={onClose}
    >
      {data ? (
        <dl className="grid grid-cols-2 gap-3 text-center">
          {[["student", data.student_count], ["assessment", data.assessment_count], ["score", data.score_count], ["class day", data.session_count]].map(([name, number]) => (
            <div key={name} className="flex flex-col-reverse rounded-2xl bg-ground px-2 py-3">
              <dt className="text-sm text-ink-soft">{count(number, name).slice(String(number).length + 1)}</dt>
              <dd className="tabular text-2xl font-bold">{number}</dd>
            </div>
          ))}
        </dl>
      ) : error ? <p className="text-bad">{error.message}</p> : <Skeleton className="h-41" label="Counting what the class has" />}
      <TextField label={`Type ${code} to confirm`} autoComplete="off" autoCapitalize="off" spellCheck={false} {...form.field("typed")} />
    </FormDialog>
  );
}
