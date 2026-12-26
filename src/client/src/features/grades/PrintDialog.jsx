import Button from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import WarningList from "./WarningList";

/** Only shown when there is something to know before printing. */
export default function PrintDialog({ warnings, onPrint, onClose }) {
  return (
    <Dialog
      open
      onClose={onClose}
      title="Print this report?"
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={onPrint}>Print anyway</Button>
        </>
      }
    >
      <WarningList warnings={warnings} />
    </Dialog>
  );
}
