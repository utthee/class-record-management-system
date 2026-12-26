import { api } from "../../api/client";
import { useApi } from "../../lib/useApi";

/** The programs that a new student can have: [{ code, name }]. */
export const usePrograms = () => useApi("programs", async () => (await api.get("/api/programs")).programs).data;
