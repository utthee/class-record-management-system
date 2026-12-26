import { ArrowDown, ArrowLeft, ArrowUp, CircleCheck, CircleOff, EllipsisVertical, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import Button, { IconButton } from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import Dialog from "../../components/ui/Dialog";
import { TextArea, TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import Menu from "../../components/ui/Menu";
import { ErrorState, Skeleton } from "../../components/ui/States";
import { blockedReason, count, moved } from "../../lib/programOutcomes";
import { checkDescription } from "../../lib/programs";
import { useApi } from "../../lib/useApi";
import { FieldError, required, useForm } from "../../lib/useForm";
import CodeChip from "../outcomes/CodeChip";
import ProgramResults from "./ProgramResults";

/** Only an existing outcome has a code to change. A new one gets the next code. */
function OutcomeDialog({ program, outcome, onSaved, onClose }) {
  const form = useForm({
    initial: { code: outcome?.code ?? "", description: outcome?.description ?? "" },
    validate: ({ code, description }) => ({ code: outcome && required(code, "Enter a code"), description: checkDescription(description) }),
    send: async ({ code, description }) => {
      if (!outcome) {
        const added = await api.post("/api/admin/program_outcomes", { program_code: program.code, description });
        return onSaved(`${added.code} added`);
      }
      try {
        await api.put(`/api/admin/program_outcomes/${outcome.id}`, { code, description });
      } catch (error) {
        throw error.status === 409 ? new FieldError("code", error.message) : error;
      }
      onSaved("Outcome saved");
    },
  });
  return (
    <FormDialog title={outcome ? `Edit ${outcome.code}` : `Add outcome (${program.next_code})`} form={form} submitLabel={outcome ? "Save changes" : "Add outcome"} sendingLabel="Saving…" onClose={onClose}>
      {outcome && <TextField label="Outcome code" maxLength={10} hint="Each outcome of the program needs its own code" {...form.field("code")} />}
      <TextArea label="Outcome description" {...form.field("description")} />
    </FormDialog>
  );
}

function RenameDialog({ program, onSaved, onClose }) {
  const form = useForm({
    initial: { name: program.name },
    validate: ({ name }) => ({ name: required(name, "Enter the name of the program") }),
    send: async ({ name }) => {
      await api.put("/api/admin/programs", { code: program.code, name });
      onSaved("Program saved");
    },
  });
  return (
    <FormDialog title={`Rename ${program.code}`} form={form} submitLabel="Save changes" sendingLabel="Saving…" onClose={onClose}>
      <TextField label="Program name" maxLength={128} {...form.field("name")} />
    </FormDialog>
  );
}

const CONFIRM = {
  deactivate: {
    button: "Deactivate",
    title: ({ code }) => `Deactivate ${code}?`,
    text: "Teachers can't link to it anymore, and it is left out of results. Its links are kept, so you can activate it again.",
    send: ({ id }) => api.put(`/api/admin/program_outcomes/${id}/status`, { is_active: false }),
    done: "Outcome deactivated",
  },
  delete: {
    button: "Delete",
    title: ({ code }) => `Delete ${code}?`,
    text: "This can't be undone. Its code will not be used again.",
    send: ({ id }) => api.delete(`/api/admin/program_outcomes/${id}`, {}),
    done: "Outcome deleted",
  },
};

export default function ProgramPage() {
  const { code } = useParams();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null); // { name, outcome }
  const [isMoving, setIsMoving] = useState(false);
  const [version, setVersion] = useState(0);
  const { data: program, error, isLoading, reload } = useApi(`admin/programs/${code}`, async () => {
    const found = (await api.get("/api/admin/programs")).programs.find((item) => item.code === code && item.name !== null);
    if (!found) throw new Error("This program was not found.");
    return found;
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={4} className="h-16" label="Loading the program" /></div>;

  const close = () => setDialog(null);
  const finish = (message) => {
    toast.success(message);
    close();
    reload();
    setVersion(version + 1); // the results change too
  };
  const open = (name, outcome) => () => {
    const reason = outcome && CONFIRM[name] ? blockedReason(name, outcome, program) : null;
    setDialog(reason ? { name: "blocked", outcome, reason, action: name } : { name, outcome });
  };
  /** Changes without a dialog. */
  const send = async (request, message) => {
    setIsMoving(true);
    try {
      await request();
      if (message) finish(message);
      else await reload();
    } catch (e) {
      toast.error(e.message);
      reload();
    }
    setIsMoving(false);
  };
  const move = (outcome, step) => () =>
    send(() => api.put("/api/admin/program_outcomes/order", { program_code: code, ids: moved(program.outcomes, outcome.id, step) }));

  const menuFor = (outcome, index) => [
    { label: "Edit", icon: Pencil, onSelect: open("outcome", outcome) },
    ...(index > 0 ? [{ label: "Move up", icon: ArrowUp, onSelect: move(outcome, -1) }] : []),
    ...(index < program.outcomes.length - 1 ? [{ label: "Move down", icon: ArrowDown, onSelect: move(outcome, 1) }] : []),
    outcome.is_active
      ? { label: "Deactivate", icon: CircleOff, onSelect: open("deactivate", outcome) }
      : { label: "Activate", icon: CircleCheck, onSelect: () => send(() => api.put(`/api/admin/program_outcomes/${outcome.id}/status`, { is_active: true }), "Outcome activated") },
    { label: "Delete", icon: Trash2, onSelect: open("delete", outcome), danger: true },
  ];

  const confirm = CONFIRM[dialog?.name];
  return (
    <>
      <Link to="/admin/programs" className="-ml-2 inline-flex min-h-11 items-center gap-2 rounded-xl px-2 font-semibold text-maroon hover:bg-hover">
        <ArrowLeft size={20} aria-hidden="true" />
        All programs
      </Link>
      <div className="mt-2 flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold break-words">{program.code}, {program.name}</h2>
          <p className="mt-1 text-ink-soft">{count(program.student_count, "student")}</p>
        </div>
        <Menu
          trigger={<IconButton icon={EllipsisVertical} label={`Options for ${program.code}`} />}
          items={[
            { label: "Rename", icon: Pencil, onSelect: open("rename") },
            { label: "Delete program", icon: Trash2, onSelect: open("deleteProgram"), danger: true },
          ]}
        />
      </div>

      <section className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-xl font-bold">Outcomes</h3>
          <Button icon={Plus} onClick={open("outcome")}>Add outcome</Button>
        </div>
        <ul className="mt-2 divide-y divide-line" aria-busy={isMoving}>
          {program.outcomes.map((outcome, index) => (
            <li key={outcome.id} className="flex items-start gap-4 py-3">
              <CodeChip className={outcome.is_active ? undefined : "bg-hover text-ink-soft"}>{outcome.code}</CodeChip>
              <div className="min-w-0 flex-1 pt-0.5">
                <p className="text-lg break-words">{outcome.description}</p>
                <p className="text-ink-soft">
                  {!outcome.is_active && <strong className="font-semibold">Not active. </strong>}
                  {outcome.link_count === 0 ? "Not linked yet" : `Linked to ${count(outcome.link_count, "learning outcome")}`}
                </p>
              </div>
              <Menu trigger={<IconButton icon={EllipsisVertical} label={`Options for ${outcome.code}`} disabled={isMoving} />} items={menuFor(outcome, index)} />
            </li>
          ))}
        </ul>
      </section>

      <ProgramResults key={`${code}/${version}`} code={code} />

      {dialog?.name === "outcome" && <OutcomeDialog program={program} outcome={dialog.outcome} onSaved={finish} onClose={close} />}
      {dialog?.name === "rename" && <RenameDialog program={program} onSaved={finish} onClose={close} />}
      {dialog?.name === "blocked" && (
        <Dialog
          open
          onClose={close}
          title={`${dialog.outcome.code} can't be ${dialog.action === "delete" ? "deleted" : "deactivated"}`}
          description={dialog.reason}
          footer={<Button variant="primary" onClick={close}>OK</Button>}
        />
      )}
      {confirm && (
        <ConfirmDialog
          title={confirm.title(dialog.outcome)}
          description={confirm.text}
          confirmLabel={confirm.button}
          workingLabel="Saving…"
          onConfirm={async () => {
            await confirm.send(dialog.outcome);
            finish(confirm.done);
          }}
          onClose={close}
        />
      )}
      {dialog?.name === "deleteProgram" && (
        <ConfirmDialog
          title={`Delete ${program.code}?`}
          description="Its outcomes are deleted too. This only works while no student and no class uses the program."
          confirmLabel="Delete program"
          workingLabel="Deleting…"
          onConfirm={async () => {
            await api.delete("/api/admin/programs", { code });
            toast.success("Program deleted");
            navigate("/admin/programs");
          }}
          onClose={close}
        />
      )}
    </>
  );
}
