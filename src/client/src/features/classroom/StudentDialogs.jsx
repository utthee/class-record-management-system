import { FileUp } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import { FormError, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { cn } from "../../lib/cn";
import { readStudentIds } from "../../lib/csv";
import { required, useForm } from "../../lib/useForm";

const countOf = (count) => `${count} ${count === 1 ? "student" : "students"}`;

export function EnrollDialog({ section, onSaved, onClose }) {
  const form = useForm({
    initial: { studentId: "" },
    validate: ({ studentId }) => ({ studentId: required(studentId, "Enter a student ID") }),
    send: async ({ studentId }) => {
      const student = await api.post("/api/add/student", { student_id: studentId.trim() }, section);
      toast.success(`${student.first_name} ${student.last_name} added`);
      onSaved();
    },
  });
  return (
    <FormDialog title="Add student" form={form} submitLabel="Add student" sendingLabel="Adding…" onClose={onClose}>
      <TextField label="Student ID" hint="For example, 2099-0001" autoComplete="off" {...form.field("studentId")} />
    </FormDialog>
  );
}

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
      <p className="mt-5">If something is wrong, ask the person who maintains this system to correct it.</p>
    </Dialog>
  );
}

export function EditStudentDialog({ student, onSaved, onClose }) {
  const form = useForm({
    initial: { ...student, program_code: student.program_code ?? "", year_level: String(student.year_level) },
    validate: (values) => ({
      student_id: required(values.student_id, "Enter the student ID"),
      first_name: required(values.first_name, "Enter the first name"),
      last_name: required(values.last_name, "Enter the last name"),
      year_level: /^[1-9]$/.test(values.year_level.trim()) ? undefined : "Enter a year from 1 to 9",
      email: /^\S+@\S+\.\S+$/.test(values.email.trim()) ? undefined : "Enter a complete email address",
    }),
    send: async (values) => {
      const cleaned = Object.fromEntries(Object.entries(values).map(([name, value]) => [name, String(value).trim()]));
      await api.post("/api/edit/student", { ...cleaned, originalId: student.student_id });
      toast.success("Student details saved");
      onSaved();
    },
  });
  const { field } = form;
  return (
    <FormDialog
      title="Edit student"
      description="These details are used in every class of yours that this student is in."
      form={form}
      submitLabel="Save changes"
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <div className="grid gap-5 sm:grid-cols-2">
        <TextField label="First name" maxLength={50} {...field("first_name")} />
        <TextField label="Last name" maxLength={50} {...field("last_name")} />
        <TextField label="Student ID" maxLength={10} className="sm:col-span-2" {...field("student_id")} />
        <TextField label="Program" maxLength={10} {...field("program_code")} />
        <TextField label="Year level" inputMode="numeric" {...field("year_level")} />
        <TextField label="Email" type="email" maxLength={255} className="sm:col-span-2" {...field("email")} />
      </div>
    </FormDialog>
  );
}

function IdList({ title, ids }) {
  if (ids.length === 0) return null;
  return (
    <div className="mt-5">
      <h3 className="font-semibold">{title}</h3>
      <p className="tabular mt-1 text-ink-soft">{ids.join(", ")}</p>
    </div>
  );
}

export function ImportDialog({ section, onSaved, onClose }) {
  const [file, setFile] = useState(null); // { name, ids }
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const input = useRef(null);

  const check = async (chosen) => {
    if (!chosen) return;
    setPreview(null);
    setFile(null);
    setError("");
    try {
      if (!chosen.name.toLowerCase().endsWith(".csv")) throw new Error("Choose a CSV file. In Excel, use Save As and pick CSV.");
      const ids = readStudentIds(await chosen.text());
      setFile({ name: chosen.name, ids });
      setPreview(await api.post("/api/import/preview", { ...section, students: ids }));
    } catch (e) {
      setError(e.message);
    }
  };

  const importStudents = async () => {
    setIsSending(true);
    setError("");
    try {
      // Send only the IDs, so extra columns never reach the server
      const form = new FormData();
      form.append("file", new File([`student_id\n${file.ids.join("\n")}\n`], "students.csv", { type: "text/csv" }));
      const { viable_data } = await api.post("/api/import/student", form, section);
      toast.success(`${countOf(viable_data.length)} added`);
      onSaved();
    } catch (e) {
      setError(e.message);
      setIsSending(false);
    }
  };

  const ready = preview?.viable_data ?? [];
  return (
    <Dialog
      open
      onClose={onClose}
      title="Import students"
      description="Use a CSV file with a column named student_id. Students must already be in the system."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" disabled={ready.length === 0 || isSending} onClick={importStudents}>
            {isSending ? "Adding…" : ready.length > 0 ? `Add ${countOf(ready.length)}` : "Add students"}
          </Button>
        </>
      }
    >
      <button
        type="button"
        onClick={() => input.current.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          check(e.dataTransfer.files[0]);
        }}
        className={cn(
          "mt-5 flex w-full flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-6 py-8 text-center transition-colors",
          isDragging ? "border-maroon bg-maroon-tint" : "border-line-strong hover:bg-ground",
        )}
      >
        <FileUp size={30} aria-hidden="true" className="text-ink-soft" />
        <span className="font-semibold break-all">{file ? file.name : "Choose a file or drop it here"}</span>
        {file && <span className="text-sm text-ink-soft">Choose a different file</span>}
      </button>
      <input
        ref={input}
        type="file"
        accept=".csv"
        aria-label="CSV file"
        tabIndex={-1}
        className="sr-only"
        onChange={(e) => {
          check(e.target.files[0]);
          e.target.value = "";
        }}
      />
      <div className="mt-5 empty:hidden"><FormError message={error} /></div>

      {file && !preview && !error && <p role="status" className="mt-5 text-ink-soft">Checking {countOf(file.ids.length)}…</p>}
      {preview && (
        <div role="status">
          <h3 className="mt-5 font-semibold">{ready.length === 0 ? "No one to add" : `Will be added (${ready.length})`}</h3>
          <ul className="mt-1 max-h-48 divide-y divide-line overflow-y-auto">
            {ready.map(({ student_id, first_name, last_name }) => (
              <li key={student_id} className="flex justify-between gap-4 py-2">
                <span>{last_name}, {first_name}</span>
                <span className="tabular text-ink-soft">{student_id}</span>
              </li>
            ))}
          </ul>
          <IdList title="Already in this class" ids={preview.already_enrolled} />
          <IdList title="Not found in the system" ids={preview.non_existent} />
        </div>
      )}
    </Dialog>
  );
}
