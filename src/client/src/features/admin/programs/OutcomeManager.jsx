import { ArrowDown, ArrowUp, CircleCheck, CircleOff, EllipsisVertical, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button, { IconButton } from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import Dialog from "../../../components/ui/Dialog";
import { TextArea, TextField } from "../../../components/ui/Field";
import FormDialog from "../../../components/ui/FormDialog";
import Menu from "../../../components/ui/Menu";
import { blockedReason, moved, usedBy } from "../../../lib/programOutcomes";
import { FieldError, required, useForm } from "../../../lib/useForm";
import CodeChip from "../../outcomes/CodeChip";
import { checkDescription } from "./programs";

/** Only an existing outcome has a code to change. A new one gets the next code. */
function OutcomeDialog({ group, outcome, onSaved, onClose }) {
  const form = useForm({
    initial: { code: outcome?.code ?? "", description: outcome?.description ?? "" },
    validate: ({ code, description }) => ({ code: outcome && required(code, "Enter a code"), description: checkDescription(description) }),
    send: async ({ code, description }) => {
      if (!outcome) {
        const added = await api.post("/api/admin/outcomes", { program_id: group.id, description });
        return onSaved(`${added.code} added`);
      }
      try {
        await api.put(`/api/admin/outcomes/${outcome.id}`, { code, description });
      } catch (error) {
        throw error.status === 409 ? new FieldError("code", error.message) : error;
      }
      onSaved("Outcome saved");
    },
  });
  return (
    <FormDialog title={outcome ? `Edit ${outcome.code}` : `Add outcome (${group.next_code})`} form={form} submitLabel={outcome ? "Save changes" : "Add outcome"} sendingLabel="Saving…" onClose={onClose}>
      {outcome && <TextField label="Outcome code" maxLength={10} hint="Each outcome in this list needs its own code" {...form.field("code")} />}
      <TextArea label="Outcome description" {...form.field("description")} />
    </FormDialog>
  );
}

const CONFIRM = {
  deactivate: {
    button: "Deactivate",
    title: ({ code }) => `Deactivate ${code}?`,
    text: "Teachers can't link to it anymore, and it is left out of results. Its links are kept, so you can activate it again.",
    send: ({ id }) => api.put(`/api/admin/outcomes/${id}/status`, { is_active: false }),
    done: "Outcome deactivated",
  },
  delete: {
    button: "Delete",
    title: ({ code }) => `Delete ${code}?`,
    text: "This can't be undone. Its code will not be used again.",
    send: ({ id }) => api.delete(`/api/admin/outcomes/${id}`, {}),
    done: "Outcome deleted",
  },
};

/**
 * The list of outcomes of a program or of general education, with everything an admin can do with them.
 * `group` comes from Flask, and `onChanged(changesResults)` loads it again.
 */
export default function OutcomeManager({ group, onChanged, emptyText }) {
  const [dialog, setDialog] = useState(null); // { name, outcome }
  const [isBusy, setIsBusy] = useState(false);

  const close = () => setDialog(null);
  const finish = (message) => {
    toast.success(message);
    close();
    onChanged(true);
  };
  const open = (name, outcome) => () => {
    const reason = outcome && CONFIRM[name] ? blockedReason(name, outcome, group) : null;
    setDialog(reason ? { name: "blocked", outcome, reason, action: name } : { name, outcome });
  };
  /** Changes without a dialog. */
  const send = async (request, message) => {
    setIsBusy(true);
    try {
      await request();
      if (message) finish(message);
      else await onChanged(false);
    } catch (e) {
      toast.error(e.message);
      onChanged(false);
    }
    setIsBusy(false);
  };
  const move = (outcome, step) => () =>
    send(() => api.put("/api/admin/outcomes/order", { program_id: group.id, ids: moved(group.outcomes, outcome.id, step) }));

  const menuFor = (outcome, index) => [
    { label: "Edit", icon: Pencil, onSelect: open("outcome", outcome) },
    ...(index > 0 ? [{ label: "Move up", icon: ArrowUp, onSelect: move(outcome, -1) }] : []),
    ...(index < group.outcomes.length - 1 ? [{ label: "Move down", icon: ArrowDown, onSelect: move(outcome, 1) }] : []),
    outcome.is_active
      ? { label: "Deactivate", icon: CircleOff, onSelect: open("deactivate", outcome) }
      : { label: "Activate", icon: CircleCheck, onSelect: () => send(() => api.put(`/api/admin/outcomes/${outcome.id}/status`, { is_active: true }), "Outcome activated") },
    { label: "Delete", icon: Trash2, onSelect: open("delete", outcome), danger: true },
  ];

  const confirm = CONFIRM[dialog?.name];
  return (
    <section className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-xl font-bold">Outcomes</h3>
        <Button icon={Plus} onClick={open("outcome")}>Add outcome</Button>
      </div>
      {group.outcomes.length === 0 && <p className="mt-3 text-ink-soft">{emptyText}</p>}
      <ul className="mt-2 divide-y divide-line" aria-busy={isBusy}>
        {group.outcomes.map((outcome, index) => (
          <li key={outcome.id} className="flex items-start gap-4 py-3">
            <CodeChip className={outcome.is_active ? undefined : "bg-hover text-ink-soft"}>{outcome.code}</CodeChip>
            <div className="min-w-0 flex-1 pt-0.5">
              <p className="text-lg break-words">{outcome.description}</p>
              <p className="text-ink-soft">
                {!outcome.is_active && <strong className="font-semibold">Not active. </strong>}
                {usedBy(outcome)}
                {outcome.needs_review && ". Imported, needs review"}
              </p>
            </div>
            <Menu trigger={<IconButton icon={EllipsisVertical} label={`Options for ${outcome.code}`} disabled={isBusy} />} items={menuFor(outcome, index)} />
          </li>
        ))}
      </ul>

      {dialog?.name === "outcome" && <OutcomeDialog group={group} outcome={dialog.outcome} onSaved={finish} onClose={close} />}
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
    </section>
  );
}
