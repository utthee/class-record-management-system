import { EllipsisVertical, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import BackLink from "../../../components/ui/BackLink";
import Button, { IconButton } from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import { SelectField, TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import Menu from "../../../components/ui/Menu";
import Notice from "../../../components/ui/Notice";
import { ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import { required, useForm } from "../../../lib/useForm";
import SourceLink from "../catalog/SourceLink";
import OutcomeManager from "./OutcomeManager";
import ProgramResults from "./ProgramResults";
import { findProgram, programUrl } from "./programs";

/** Corrects the name, college and department. Saving it also finishes the review of the program itself. */
function EditDialog({ program, onSaved, onClose }) {
  const { data } = useApi("admin/departments/program", () => api.get("/api/admin/departments"));
  const form = useForm({
    initial: { name: program.name, college: String(program.college_id ?? ""), department: String(program.department_id ?? "") },
    validate: ({ name }) => ({ name: required(name, "Enter the name of the program") }),
    send: async ({ name, college, department }) => {
      await api.put(`/api/admin/programs/${program.id}`, { name, college_id: college ? Number(college) : null, department_id: department ? Number(department) : null });
      onSaved("Program saved");
    },
  });
  const options = (rows, label) => [{ value: "", label: "Not chosen yet" }, ...rows.map((row) => ({ value: String(row.id), label: label(row) }))];
  const changeCollege = (value) => {
    form.set("college", value);
    form.set("department", "");
  };
  return (
    <FormDialog title={`Edit ${program.code}`} form={form} submitLabel="Save changes" sendingLabel="Saving…" onClose={onClose}>
      <TextField label="Program name" maxLength={128} {...form.field("name")} />
      {data && (
        <>
          <SelectField label="College" options={options(data.colleges, ({ code, name }) => `${code}, ${name}`)} {...form.field("college")} onChange={changeCollege} />
          <SelectField label="Department" options={options(data.departments.filter(({ college_id }) => String(college_id) === form.values.college), ({ name }) => name)} {...form.field("department")} />
        </>
      )}
    </FormDialog>
  );
}

export default function ProgramPage() {
  const { programId } = useParams();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null);
  const [version, setVersion] = useState(0);
  const { data: program, error, isLoading, reload } = useApi(`admin/programs/${programId}`, async () => {
    const found = findProgram((await api.get("/api/admin/programs")).programs, programId);
    if (!found) throw new Error("This program was not found.");
    return found;
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={4} className="h-16" label="Loading the program" /></div>;
  if (program.name === null) return <Navigate to={programUrl(program, "/setup")} replace />;
  // An old address with the code of the program
  if (programUrl(program) !== `/admin/programs/${programId}`) return <Navigate to={programUrl(program)} replace />;

  const close = () => setDialog(null);
  const isWaiting = program.needs_review || program.outcomes.some(({ needs_review }) => needs_review);
  return (
    <>
      <BackLink to="/admin/programs">All programs</BackLink>
      <div className="mt-2 flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold break-words">{program.code}, {program.name}</h2>
          <p className="mt-1 text-ink-soft">{[program.college, program.department].filter(Boolean).join(", ") || "No college"}. {count(program.student_count, "student")}, {count(program.course_count, "course")}</p>
          <p className="mt-1 empty:hidden"><SourceLink url={program.source} /></p>
        </div>
        <Menu
          trigger={<IconButton icon={EllipsisVertical} label={`Options for ${program.code}`} />}
          items={[
            { label: "Edit", icon: Pencil, onSelect: () => setDialog("edit") },
            { label: "Delete program", icon: Trash2, onSelect: () => setDialog("delete"), danger: true },
          ]}
        />
      </div>

      {isWaiting && (
        <div className="mt-6">
          <Notice title="This program was imported and needs a review." action={<Button onClick={() => navigate("/admin/programs/review")}>Review imported items</Button>}>
            Check its name, outcomes and courses. Teachers can already use them.
          </Notice>
        </div>
      )}

      <OutcomeManager
        group={program}
        emptyText="Add at least one outcome, so teachers can link to it."
        onChanged={(changesResults) => {
          if (changesResults) setVersion(version + 1);
          return reload();
        }}
      />
      <ProgramResults key={`${program.id}/${version}`} group={program} />

      {dialog === "edit" && (
        <EditDialog
          program={program}
          onSaved={(message) => {
            toast.success(message);
            close();
            reload();
          }}
          onClose={close}
        />
      )}
      {dialog === "delete" && (
        <ConfirmDialog
          title={`Delete ${program.code}?`}
          description="Its outcomes are deleted too. This only works while no student, course or class uses the program."
          confirmLabel="Delete program"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete(`/api/admin/programs/${program.id}`, {});
            toast.success("Program deleted");
            navigate("/admin/programs");
          }}
          onClose={close}
        />
      )}
    </>
  );
}
