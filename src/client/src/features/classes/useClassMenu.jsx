import { Copy, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { classUrl } from "../../lib/classes";
import DeleteClassDialog from "./DeleteClassDialog";
import DuplicateClassDialog from "./DuplicateClassDialog";

/** What can be done with a class: `itemsFor(item)` for a Menu, and the dialog that is open. */
export function useClassMenu({ onDeleted } = {}) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(null); // { name, item }
  const close = () => setOpen(null);

  const itemsFor = (item) => [
    { label: "Edit class", icon: Pencil, onSelect: () => navigate(classUrl(item, "edit")) },
    { label: "Duplicate class", icon: Copy, onSelect: () => setOpen({ name: "duplicate", item }) },
    { label: "Delete class", icon: Trash2, onSelect: () => setOpen({ name: "delete", item }), danger: true },
  ];
  const dialog = (
    <>
      {open?.name === "duplicate" && <DuplicateClassDialog item={open.item} onClose={close} />}
      {open?.name === "delete" && <DeleteClassDialog item={open.item} onDeleted={onDeleted} onClose={close} />}
    </>
  );
  return { itemsFor, dialog };
}
