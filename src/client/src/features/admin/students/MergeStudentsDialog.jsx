import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import Dialog from "../../../components/ui/Dialog";
import { FormError, TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import { termLabel } from "../../../lib/classes";
import { count } from "../../../lib/count";
import { required, useForm } from "../../../lib/useForm";

const nameOf = ({ first_name, last_name, student_number }) => `${first_name} ${last_name} (${student_number})`;

function ConfirmStep({ plan, onMerged, onBack, onClose }) {
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const { duplicate, correct, classes, score_count, has_conflict } = plan;
  const merge = async () => {
    setIsSaving(true);
    setError("");
    try {
      await api.post("/api/admin/students/merge", { duplicate_id: duplicate.student_number, correct_id: correct.student_number, token: plan.token });
      toast.success(`${duplicate.student_number} merged into ${correct.student_number}`);
      onMerged();
    } catch (e) {
      setError(e.message);
      setIsSaving(false);
    }
  };
  return (
    <Dialog
      open
      onClose={onClose}
      title={has_conflict ? "These students can't be merged yet" : "Merge these students?"}
      footer={
        <>
          <Button onClick={onBack}>Back</Button>
          {has_conflict
            ? <Button variant="primary" onClick={onClose}>Done</Button>
            : <Button variant="primary" disabled={isSaving} onClick={merge}>{isSaving ? "Merging…" : "Merge students"}</Button>}
        </>
      }
    >
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        <dt className="text-ink-soft">Duplicate</dt><dd className="font-semibold break-words">{nameOf(duplicate)}</dd>
        <dt className="text-ink-soft">Keep</dt><dd className="font-semibold break-words">{nameOf(correct)}</dd>
      </dl>
      <h3 className="mt-5 font-semibold">{classes.length === 0 ? "The duplicate is in no class" : has_conflict ? "Classes of the duplicate" : `What moves: ${count(classes.length, "class", "classes")} and ${count(score_count, "score")}`}</h3>
      <ul className="mt-1 divide-y divide-line">
        {classes.map((item) => (
          <li key={[item.academic_year, item.semester, item.section_code, item.course_code].join("/")} className="py-2">
            <p><strong className="font-semibold">{item.course_code} {item.section_code}</strong>, {termLabel(item)}{item.is_deleted && " (deleted class)"}</p>
            {item.is_conflict
              ? <p className="font-semibold text-bad">Both have scores or attendance here.</p>
              : <p className="text-ink-soft">{count(item.duplicate_scores, "score")}{item.duplicate_marks > 0 && ` and ${count(item.duplicate_marks, "attendance mark")}`}{item.has_correct && ". The correct student is in this class too"}</p>}
          </li>
        ))}
      </ul>
      <p className="mt-4 text-ink-soft">
        {has_conflict
          ? "Nothing was changed. Ask the teacher of that class which ones are right, and to remove the other student from the class. Then try again."
          : "Then the duplicate is removed. The details of the correct student do not change. This can't be undone."}
      </p>
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}

/** Moves everything of a duplicate to the correct student. */
export default function MergeStudentsDialog({ duplicateId = "", onMerged, onClose }) {
  const [plan, setPlan] = useState(null);
  const [ids, setIds] = useState({ duplicate_id: duplicateId, correct_id: "" });
  const form = useForm({
    initial: ids,
    validate: (values) => ({
      duplicate_id: required(values.duplicate_id, "Enter the ID of the duplicate"),
      correct_id: required(values.correct_id, "Enter the ID of the correct student"),
    }),
    send: async (values) => {
      setPlan(await api.post("/api/admin/students/merge/preview", values));
      setIds(values);
    },
  });
  if (plan) return <ConfirmStep plan={plan} onMerged={onMerged} onBack={() => setPlan(null)} onClose={onClose} />;
  return (
    <FormDialog title="Merge a duplicate" description="Everything of the duplicate moves to the correct student. You see what moves first." form={form} submitLabel="Next" sendingLabel="Checking…" onClose={onClose}>
      <TextField label="ID of the duplicate" hint="This one is removed" autoComplete="off" {...form.field("duplicate_id")} />
      <TextField label="ID of the correct student" hint="This one stays" autoComplete="off" {...form.field("correct_id")} />
    </FormDialog>
  );
}
