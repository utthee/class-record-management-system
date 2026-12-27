import { useState } from "react";
import { ClassTargetDialog, OutcomeTargetDialog } from "./TargetDialogs";

/** Opens the dialogs that change targets: `openClass()` and `openOutcome(outcome)`. */
export function useTargetDialogs({ classInfo, classTarget, outcomes, onSaved }) {
  const [open, setOpen] = useState(null); // "class" or an LO
  const close = () => setOpen(null);
  const props = {
    classInfo,
    onClose: close,
    onSaved: () => {
      close();
      onSaved();
    },
  };
  return {
    openClass: () => setOpen("class"),
    openOutcome: setOpen,
    dialog: open && (open === "class"
      ? <ClassTargetDialog {...props} target={classTarget} outcomes={outcomes} />
      : <OutcomeTargetDialog {...props} outcome={open} classTarget={classTarget} />),
  };
}
