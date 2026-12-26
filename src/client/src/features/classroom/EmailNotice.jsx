import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import { shortDate } from "../../lib/changeLog";

/** Says that an admin changed an email. "Got it" hides it for this teacher only. */
export default function EmailNotice({ student, onDismissed }) {
  const [isSaving, setIsSaving] = useState(false);

  const dismiss = async () => {
    setIsSaving(true);
    try {
      // The address shows which change was seen, in case it changes again right now
      await api.post("/api/student/email_notice/dismiss", { student_id: student.student_id, email: student.email });
      onDismissed();
    } catch (error) {
      toast.error(error.message);
      setIsSaving(false);
    }
  };

  return (
    <p className="flex flex-wrap items-center gap-x-3 text-sm font-semibold text-warn">
      Email changed on {shortDate(student.email_changed_at)}
      <button
        type="button"
        disabled={isSaving}
        onClick={dismiss}
        aria-label={`Got it, hide the email notice for ${student.first_name} ${student.last_name}`}
        className="min-h-9 rounded-full px-2 underline underline-offset-4 hover:bg-hover disabled:opacity-50"
      >
        Got it
      </button>
    </p>
  );
}
