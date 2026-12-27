import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import WarningList from "./WarningList";

const TEXTS = {
  print: { title: "Print this report?", confirm: "Print anyway" },
  export: { title: "Export this class?", confirm: "Export anyway" },
};

/** Only shown when there is something to know before printing or exporting. */
export default function ReportDialog({ action, warnings, onConfirm, onClose }) {
  const { title, confirm } = TEXTS[action];
  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={onConfirm}>{confirm}</Button>
        </>
      }
    >
      <WarningList warnings={warnings} />
    </Dialog>
  );
}
