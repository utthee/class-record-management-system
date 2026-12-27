import { useNavigate } from "react-router-dom";
import { useSession } from "../../app/sessionContext";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import { classUrl, termLabel } from "../../lib/classes";
import { restoreClass } from "./restoreClass";

/** Offers the deleted class that has the same codes and term as a new one. */
export default function RestoreClassDialog({ item, onRestored, onClose }) {
  const navigate = useNavigate();
  const { classes } = useSession();
  return (
    <ConfirmDialog
      title={`Restore ${item.course_code} ${item.section_code}?`}
      description={`You deleted this class before (${termLabel(item)}). You can restore it with its students, assessments and scores. What you typed here will not be used. To make a new class, go back and change the section or the term.`}
      confirmLabel="Restore class"
      workingLabel="Restoring…"
      onConfirm={async () => {
        await restoreClass(item, classes);
        onRestored?.();
        navigate(classUrl(item, "overview"), { replace: true });
      }}
      onClose={onClose}
    />
  );
}
