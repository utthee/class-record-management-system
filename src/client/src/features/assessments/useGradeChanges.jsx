import { useState } from "react";
import GradeChangesDialog from "./GradeChangesDialog";

/**
 * For changes that Flask only saves after the teacher saw the old and new grades. `request(body)` sends the
 * change, and onSaved runs once it is saved. Returns { send, dialog }: send(body) sends it, or opens the dialog.
 */
export function useGradeChanges({ request, onSaved }) {
  const [plan, setPlan] = useState(null);

  const send = async (body) => {
    try {
      await request(body);
    } catch (error) {
      if (error.code !== "confirm_grades") throw error;
      setPlan({ ...error.data, body });
      return;
    }
    onSaved();
  };
  const confirm = async () => {
    try {
      await request({ ...plan.body, token: plan.token });
    } catch (error) {
      // A score was changed in the meantime, so show how it is now
      if (error.code === "confirm_grades") setPlan({ ...error.data, body: plan.body });
      throw error;
    }
    setPlan(null);
    onSaved();
  };

  return { send, dialog: plan && <GradeChangesDialog plan={plan} onConfirm={confirm} onClose={() => setPlan(null)} /> };
}
