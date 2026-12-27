import { useId } from "react";
import { TextField } from "../../components/ui/Field";
import FormDialog from "../../components/ui/FormDialog";
import { count } from "../../lib/count";
import { FieldError, required, useForm } from "../../lib/useForm";
import { today } from "./attendance";

/** Adds a class day, or changes the date and label of `session`. `send(body)` saves it. */
export default function SessionDialog({ session, markCount = 0, send, onClose }) {
  const labels = useId();
  const form = useForm({
    initial: session ? { held_on: session.held_on, label: session.label } : { held_on: today(), label: "" },
    validate: ({ held_on }) => ({ held_on: required(held_on, "Choose a date") }),
    send: async ({ held_on, label }) => {
      try {
        await send({ held_on, label: label.trim() });
      } catch (error) {
        throw error.code === "same_day" ? new FieldError("label", error.message) : error;
      }
    },
  });
  return (
    <FormDialog
      title={session ? "Edit this class day?" : "Add a class day"}
      description={session && markCount > 0 ? `Its attendance stays: ${count(markCount, "student is", "students are")} marked.` : undefined}
      form={form}
      submitLabel={session ? "Save changes" : "Add class day"}
      sendingLabel="Saving…"
      onClose={onClose}
    >
      <TextField label="Date" type="date" {...form.field("held_on")} />
      <TextField label="Label (optional)" maxLength={50} list={labels} hint="Such as Lecture or Lab. A second one on the same day needs a label." autoComplete="off" {...form.field("label")} />
      <datalist id={labels}><option value="Lecture" /><option value="Lab" /></datalist>
    </FormDialog>
  );
}
