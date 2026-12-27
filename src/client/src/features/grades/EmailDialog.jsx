import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import { FormError } from "../../components/ui/Field";
import { finalGrade } from "../../lib/labels";
import { loadSchoolLogo } from "../../lib/schoolLogo";
import EmailNotice from "../students/EmailNotice";
import { gradeEmail } from "./gradeEmail";
import { loadReport } from "./gradeReport";
import { countOf } from "./gradeWarnings";
import WarningList from "./WarningList";

const BATCH_SIZE = 50; // the most Flask accepts at once. With the logo of the school it is 1, see email_service.py

/**
 * Confirms, then sends. `students` are the rows from the grades table. onClose gets
 * true if a notice was dismissed, so those rows can be loaded again.
 */
export default function EmailDialog({ classInfo, details, students, warnings, onClose }) {
  const { user } = useSession();
  const [sentIds, setSentIds] = useState([]);
  const [dismissedIds, setDismissedIds] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");

  const withEmail = students.filter(({ email }) => email);
  const waiting = withEmail.filter(({ student_number }) => !sentIds.includes(student_number));
  const changedEmails = waiting.filter((student) => student.email_changed_at && !dismissedIds.includes(student.student_number));
  const isSingle = students.length === 1;
  const [first] = students;

  const close = () => onClose(dismissedIds.length > 0);

  const send = async () => {
    setIsSending(true);
    setError("");
    try {
      const report = await loadReport(classInfo);
      const emails = report.students
        .filter(({ student_number }) => waiting.some((student) => student.student_number === student_number))
        .map((student) => ({
          id: student.student_number,
          ...gradeEmail({ student, assessments: report.assessments, categories: report.categories, minimums: report.minimums, classInfo, courseName: details.course_name, teacher: user.name }),
        }));

      let message = "";
      if (isSingle) {
        const [{ to, subject, html, text }] = emails;
        ({ message } = await api.post("/api/emails", { to, subject, html_content: html, text_content: text }));
      } else {
        const size = (await loadSchoolLogo()) ? 1 : BATCH_SIZE;
        for (let start = 0; start < emails.length; start += size) {
          const batch = emails.slice(start, start + size);
          const body = { emails: batch.map(({ to, subject, html, text }) => ({ to, subject, html, text })) };
          ({ message } = await api.post("/api/emails/batch", body));
          // If a later batch fails, trying again must not email these students twice
          setSentIds((ids) => [...ids, ...batch.map(({ id }) => id)]);
        }
      }
      toast.success(message, { duration: 8000 });
      close();
    } catch (e) {
      setError(e.message);
      setIsSending(false);
    }
  };

  return (
    <Dialog
      open
      onClose={() => !isSending && close()}
      title={isSingle ? `Email grades to ${first.first_name} ${first.last_name}?` : `Email grades to ${countOf(waiting.length)}?`}
      description={isSingle ? first.email || "This student has no email address." : `Each student gets only their own scores, percentage and ${finalGrade}.`}
      footer={
        <>
          <Button onClick={close} disabled={isSending}>Cancel</Button>
          <Button variant="primary" onClick={send} disabled={isSending || waiting.length === 0}>{isSending ? "Sending…" : warnings.length + changedEmails.length > 0 ? "Send anyway" : "Send"}</Button>
        </>
      }
    >
      <div className="mt-4 space-y-3 empty:hidden">
        <WarningList warnings={warnings} />
        {changedEmails.length > 0 && (
          <div className="rounded-xl bg-warn-tint px-4 py-3 text-warn">
            <p className="font-semibold">Check {changedEmails.length === 1 ? "this address" : "these addresses"} first. An administrator changed {changedEmails.length === 1 ? "it" : "them"}:</p>
            <ul className="mt-2 max-h-40 space-y-2 overflow-y-auto">
              {changedEmails.map((student) => (
                <li key={student.student_number}>
                  <p>{student.first_name} {student.last_name}</p>
                  <p className="break-all">{student.email}</p>
                  <EmailNotice student={student} onDismissed={() => setDismissedIds((ids) => [...ids, student.student_number])} />
                </li>
              ))}
            </ul>
          </div>
        )}
        {withEmail.length < students.length && !isSingle && (
          <p className="rounded-xl bg-warn-tint px-4 py-3 text-warn">{countOf(students.length - withEmail.length)} without an email address will be skipped.</p>
        )}
        {isSending && sentIds.length > 0 && <p role="status">{sentIds.length} of {withEmail.length} emailed. Keep this window open.</p>}
        {error && sentIds.length > 0 && <p>{countOf(sentIds.length)} already emailed. Send again to reach the rest.</p>}
        <FormError message={error} />
      </div>
    </Dialog>
  );
}
