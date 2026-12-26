import { useState } from "react";
import Button from "./Button";
import Dialog from "./Dialog";
import { FormError } from "./Field";

/** Asks before something that cannot be undone. Stays open if it fails. */
export default function ConfirmDialog({ title, description, confirmLabel, workingLabel, onConfirm, onClose, children }) {
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState("");

  const confirm = async () => {
    setIsWorking(true);
    setError("");
    try {
      await onConfirm();
    } catch (e) {
      setError(e.message);
      setIsWorking(false);
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      description={description}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" disabled={isWorking} onClick={confirm}>{isWorking ? workingLabel : confirmLabel}</Button>
        </>
      }
    >
      {children}
      <div className="mt-4 empty:hidden"><FormError message={error} /></div>
    </Dialog>
  );
}
