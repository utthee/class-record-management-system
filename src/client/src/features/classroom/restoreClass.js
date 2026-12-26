import { toast } from "sonner";
import { api } from "../../api/client";
import { sectionOf } from "../../lib/classes";

/** Restores a deleted class and shows it on Home and in the sidebar again. */
export async function restoreClass(item, classes) {
  await api.post("/api/section/restore", sectionOf(item));
  classes.reload();
  toast.success("Class restored");
}
