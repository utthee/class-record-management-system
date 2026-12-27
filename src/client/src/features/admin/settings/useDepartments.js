import { api } from "../../../api/client";
import { useApi } from "../../../lib/useApi";

/** The departments as options for a SelectField. Empty while they load. */
export function useDepartments() {
  const { data } = useApi("admin/departments/options", () => api.get("/api/admin/departments"));
  return (data?.departments ?? []).map(({ id, name, college }) => ({ value: String(id), label: college ? `${name} (${college})` : name }));
}
