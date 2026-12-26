import { useId } from "react";
import { cn } from "../../lib/cn";
import Button from "./Button";
import Dialog from "./Dialog";
import { FormError } from "./Field";

/** A dialog around a useForm form. */
export default function FormDialog({ title, description, form, submitLabel, sendingLabel, onClose, children }) {
  const id = useId();
  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      description={description}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" form={id} variant="primary" disabled={form.isSending}>
            {form.isSending ? sendingLabel : submitLabel}
          </Button>
        </>
      }
    >
      <form id={id} {...form.formProps} className={cn("space-y-5", description ? "mt-5" : "mt-1")}>
        {children}
        <FormError message={form.sendError} />
      </form>
    </Dialog>
  );
}
