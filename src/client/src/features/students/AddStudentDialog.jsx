import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import Avatar from "../../components/ui/Avatar";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import { FormError, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { isSchoolEmail, SCHOOL_DOMAIN } from "../../lib/schoolEmail";
import { classApi } from "../../lib/classes";
import { cleanStudent } from "../../lib/students";
import { FieldError, required, useForm } from "../../lib/useForm";
import NewStudentFields from "./NewStudentFields";
import { usePrograms } from "./usePrograms";

const nameOf = ({ first_name, last_name }) => `${first_name} ${last_name}`;

function IdStep({ lookUp, onClose }) {
  const form = useForm({
    initial: { studentId: "" },
    validate: ({ studentId }) => ({ studentId: required(studentId, "Enter a student ID") }),
    send: async ({ studentId }) => {
      try {
        await lookUp(studentId.trim());
      } catch (error) {
        throw error.status === 400 ? new FieldError("studentId", error.message) : error;
      }
    },
  });
  return (
    <FormDialog title="Add student" description="Start with the ID, to see if the student is already in the system." form={form} submitLabel="Next" sendingLabel="Searching…" onClose={onClose}>
      <TextField label="Student ID" hint="For example, 2026-0001" autoComplete="off" {...form.field("studentId")} />
    </FormDialog>
  );
}

function FoundStep({ classInfo, student, isEnrolled, onSaved, onBack, onClose }) {
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");
  const add = async () => {
    setIsSaving(true);
    setError("");
    try {
      await api.post(classApi(classInfo, "students"), { student_number: student.student_number });
      toast.success(`${nameOf(student)} added`);
      onSaved();
    } catch (e) {
      setError(e.message);
      setIsSaving(false);
    }
  };
  return (
    <Dialog
      open
      onClose={onClose}
      title={isEnrolled ? "Already in this class" : "Is this the right student?"}
      footer={
        <>
          <Button onClick={onBack}>Back</Button>
          {isEnrolled
            ? <Button variant="primary" onClick={onClose}>Done</Button>
            : <Button variant="primary" disabled={isSaving} onClick={add}>{isSaving ? "Adding…" : "Add to class"}</Button>}
        </>
      }
    >
      <div className="mt-2 flex items-center gap-4 rounded-2xl bg-ground px-4 py-4">
        <Avatar firstName={student.first_name} lastName={student.last_name} className="size-12 text-base" />
        <div className="min-w-0">
          <p className="text-lg font-semibold break-words">{nameOf(student)}</p>
          <p className="tabular text-ink-soft">{student.student_number}</p>
        </div>
      </div>
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}

/** Students with the same name and nearly the same ID. The teacher decides who it is. */
function SimilarStudents({ students, isDifferent, onChange, onUse }) {
  return (
    <div role="alert" className="rounded-2xl bg-warn-tint px-4 py-3 text-warn">
      <p><strong className="font-semibold">Is this the same person?</strong> A student with the same name has nearly the same ID.</p>
      <ul className="mt-2 space-y-2">
        {students.map((student) => (
          <li key={student.student_number} className="flex flex-wrap items-center justify-between gap-2">
            <span><strong className="font-semibold">{nameOf(student)}</strong> <span className="tabular">{student.student_number}</span></span>
            <Button onClick={() => onUse(student.student_number)} aria-label={`Use ${nameOf(student)}, ${student.student_number}`}>Use this student</Button>
          </li>
        ))}
      </ul>
      <label className="mt-3 flex min-h-11 items-center gap-3 font-semibold">
        <input type="checkbox" checked={isDifferent} onChange={(e) => onChange(e.target.checked)} className="size-5 shrink-0 accent-maroon" />
        No, this is a different person
      </label>
    </div>
  );
}

function NewStep({ classInfo, studentId, lookUp, onSaved, onClose }) {
  const programs = usePrograms();
  const [similar, setSimilar] = useState([]);
  const [isDifferent, setIsDifferent] = useState(false);
  const form = useForm({
    initial: { student_number: studentId, first_name: "", last_name: "", email: "", program_code: "", year_level: "" },
    validate: (values) => ({
      first_name: required(values.first_name, "Enter the first name"),
      last_name: required(values.last_name, "Enter the last name"),
      email: isSchoolEmail(values.email) ? undefined : `Use an email that ends in @${SCHOOL_DOMAIN}`,
      program_code: required(values.program_code, "Choose a program"),
      year_level: /^[1-9]$/.test(values.year_level.trim()) ? undefined : "Enter a year from 1 to 9",
    }),
    send: async (values) => {
      const student = cleanStudent(values);
      if (similar.length > 0 && !isDifferent) throw new Error("Choose the existing student, or confirm that this is a different person.");
      try {
        await api.post(classApi(classInfo, "students/new"), { student, not_duplicates: isDifferent ? [studentId] : [] });
      } catch (error) {
        if (error.code === "possible_duplicate") {
          setIsDifferent(false);
          return setSimilar(error.data.similar);
        }
        if (error.code === "just_added") {
          // Another teacher was faster. If it is the same ID, the student can be confirmed now
          await lookUp(studentId);
        }
        throw error.data?.errors ? new FieldError(error.data.errors, error.message) : error;
      }
      toast.success(`${nameOf(student)} created and added`);
      onSaved();
    },
  });
  return (
    <FormDialog
      title="New student"
      description={`${studentId} is not in the system yet. An administrator checks the details later. You can already record scores.`}
      form={form}
      submitLabel="Create and add"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <NewStudentFields field={form.field} programs={programs} />
      {similar.length > 0 && <SimilarStudents students={similar} isDifferent={isDifferent} onChange={setIsDifferent} onUse={(id) => lookUp(id).catch((e) => toast.error(e.message))} />}
    </FormDialog>
  );
}

/** Finds a student by ID first. Only someone who is not in the system yet needs more details. */
export default function AddStudentDialog({ classInfo, onSaved, onClose }) {
  const [step, setStep] = useState({ name: "id" });
  const lookUp = async (studentId) => {
    const { status, student } = await api.get(classApi(classInfo, "students/lookup"), { student_number: studentId });
    setStep(status === "new" ? { name: "new", studentId } : { name: "found", student, isEnrolled: status === "enrolled" });
  };
  const props = { classInfo, lookUp, onSaved, onClose };
  if (step.name === "found") return <FoundStep key={step.student.student_number} {...props} {...step} onBack={() => setStep({ name: "id" })} />;
  if (step.name === "new") return <NewStep {...props} studentId={step.studentId} />;
  return <IdStep {...props} />;
}
