import { api } from "../../api/client";
import { classApi } from "../../lib/classes";

/** Download the Excel file of a class. Flask makes it from what is saved. Returns its name. */
export async function exportClass(classInfo) {
  const { name, blob } = await api.file(classApi(classInfo, "export"));
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  // Some phones only start to read the file after a moment
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  return name;
}
