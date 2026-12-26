import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import { FormError } from "../../components/ui/Field";
import { gradeEmail } from "../../lib/gradeEmail";
import { loadReport } from "../../lib/gradeReport";

const BATCH_SIZE = 50; // the most Flask accepts at once
const countOf = (count) => `${count} ${count === 1 ? "student" : "students"}`;

/** Confirms, then sends. `students` are the rows from the grades table. */
export default function EmailDialog({ section, details, students, hasZero, onClose }) {
  const { user } = useSession();
  const [sentIds, setSentIds] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");

  const withEmail = students.filter(({ email }) => email);
  const waiting = withEmail.filter(({ student_id }) => !sentIds.includes(student_id));
  const withZero = withEmail.filter(hasZero).length;
  const isSingle = students.length === 1;
  const [first] = students;

  const send = async () => {
    setIsSending(true);
    setError("");
    try {
      const report = await loadReport(section);
      const emails = report.students
        .filter(({ student_id }) => waiting.some((student) => student.student_id === student_id))
        .map((student) => ({
          id: student.student_id,
          ...gradeEmail({ student, assessments: report.assessments, section, subjectName: details.subject_name, teacher: user.name }),
        }));

      let message = "";
      if (isSingle) {
        const [{ to, subject, html, text }] = emails;
        ({ message } = await api.post("/api/class_record/send_email", { to, subject, html_content: html, text_content: text }));
      } else {
        for (let start = 0; start < emails.length; start += BATCH_SIZE) {
          const batch = emails.slice(start, start + BATCH_SIZE);
          const body = { emails: batch.map(({ to, subject, html, text }) => ({ to, subject, html, text })) };
          ({ message } = await api.post("/api/class_record/send_email_batch", body));
          // If a later batch fails, trying again must not email these students twice
          setSentIds((ids) => [...ids, ...batch.map(({ id }) => id)]);
        }
      }
      toast.success(message, { duration: 8000 });
      onClose();
    } catch (e) {
      setError(e.message);
      setIsSending(false);
    }
  };

  return (
    <Dialog
      open
      onClose={() => !isSending && onClose()}
      title={isSingle ? `Email grades to ${first.first_name} ${first.last_name}?` : `Email grades to ${countOf(waiting.length)}?`}
      description={isSingle ? first.email || "This student has no email address." : "Each student gets only their own scores, percentage, and GWA."}
      footer={
        <>
          <Button onClick={onClose} disabled={isSending}>Cancel</Button>
          <Button variant="primary" onClick={send} disabled={isSending || waiting.length === 0}>{isSending ? "Sending…" : "Send"}</Button>
        </>
      }
    >
      <div className="mt-4 space-y-3 empty:hidden">
        {withZero > 0 && (
          <p className="rounded-xl bg-warn-tint px-4 py-3 text-warn">
            {isSingle ? "This student has" : `${countOf(withZero)} ${withZero === 1 ? "has" : "have"}`} at least one score of 0. That
            may mean the work has not been scored yet.
          </p>
        )}
        {withEmail.length < students.length && !isSingle && (
          <p className="rounded-xl bg-warn-tint px-4 py-3 text-warn">{countOf(students.length - withEmail.length)} without an email address will be skipped.</p>
        )}
        {error && sentIds.length > 0 && <p>{countOf(sentIds.length)} already emailed. Send again to reach the rest.</p>}
        <FormError message={error} />
      </div>
    </Dialog>
  );
}
