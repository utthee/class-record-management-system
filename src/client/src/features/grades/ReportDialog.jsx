import { useState } from "react";
import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import WarningList from "./WarningList";

const TEXTS = {
  print: { title: "Print this report?", confirm: "Print", anyway: "Print anyway" },
  export: { title: "Export this class?", confirm: "Export", anyway: "Export anyway" },
};

/** What to know or to choose before printing or exporting. With hasOption, attendance can be added. */
export default function ReportDialog({ action, warnings, hasOption = false, onConfirm, onClose }) {
  const [withAttendance, setWithAttendance] = useState(false);
  const { title, confirm, anyway } = TEXTS[action];
  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={() => onConfirm({ withAttendance })}>{warnings.length > 0 ? anyway : confirm}</Button>
        </>
      }
    >
      <WarningList warnings={warnings} />
      {hasOption && (
        <label className="mt-3 flex min-h-11 cursor-pointer items-start gap-3">
          <input type="checkbox" checked={withAttendance} onChange={(e) => setWithAttendance(e.target.checked)} className="mt-0.5 size-5 shrink-0 accent-maroon" />
          <span><span className="block font-semibold">Include attendance</span><span className="text-ink-soft">Adds pages with the attendance of every student.</span></span>
        </label>
      )}
    </Dialog>
  );
}
