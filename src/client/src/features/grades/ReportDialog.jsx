import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import WarningList from "./WarningList";

const TEXTS = {
  print: { title: "Print this report?", anyway: "Print anyway" },
  export: { title: "Export this class?", anyway: "Export anyway" },
};

/** What to know before printing or exporting. */
export default function ReportDialog({ action, warnings, onConfirm, onClose }) {
  const { title, anyway } = TEXTS[action];
  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={onConfirm}>{anyway}</Button>
        </>
      }
    >
      <WarningList warnings={warnings} />
    </Dialog>
  );
}
