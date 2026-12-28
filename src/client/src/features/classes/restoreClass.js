import { toast } from "sonner";
import { api } from "../../api/client";
import { classApi } from "../../lib/classes";

/** The message with Undo after deleting a class. Shell hides it when Home is left. */
export const DELETED = "class-deleted";

/** Restores a deleted class and shows it on Home and in the sidebar again. */
export async function restoreClass(item, classes) {
  await api.post(classApi(item, "restore"));
  classes.reload();
  toast.success("Class restored");
}
