import { EllipsisVertical, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import BackLink from "../../components/ui/BackLink";
import { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import Menu from "../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { count } from "../../lib/programOutcomes";
import { findProgram, programUrl } from "../../lib/programs";
import { useApi } from "../../lib/useApi";
import { required, useForm } from "../../lib/useForm";
import OutcomeManager from "./OutcomeManager";
import ProgramResults from "./ProgramResults";

function RenameDialog({ program, onSaved, onClose }) {
  const form = useForm({
    initial: { name: program.name },
    validate: ({ name }) => ({ name: required(name, "Enter the name of the program") }),
    send: async ({ name }) => {
      await api.put(`/api/admin/programs/${program.id}`, { name });
      onSaved("Program saved");
    },
  });
  return (
    <FormDialog title={`Rename ${program.code}`} form={form} submitLabel="Save changes" sendingLabel="Saving…" onClose={onClose}>
      <TextField label="Program name" maxLength={128} {...form.field("name")} />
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
  return (
    <>
      <BackLink to="/admin/programs">All programs</BackLink>
      <div className="mt-2 flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold break-words">{program.code}, {program.name}</h2>
          <p className="mt-1 text-ink-soft">{count(program.student_count, "student")}, {count(program.course_count, "course")}</p>
        </div>
        <Menu
          trigger={<IconButton icon={EllipsisVertical} label={`Options for ${program.code}`} />}
          items={[
            { label: "Rename", icon: Pencil, onSelect: () => setDialog("rename") },
            { label: "Delete program", icon: Trash2, onSelect: () => setDialog("delete"), danger: true },
          ]}
        />
      </div>

      <OutcomeManager
        group={program}
        emptyText="Add at least one outcome, so teachers can link to it."
        onChanged={(changesResults) => {
          if (changesResults) setVersion(version + 1);
          return reload();
        }}
      />
      <ProgramResults key={`${program.id}/${version}`} group={program} />

      {dialog === "rename" && (
        <RenameDialog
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
