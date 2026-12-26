import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import { ClassesContext } from "./classesContext";

export default function ClassesProvider({ children }) {
  const [classes, setClasses] = useState([]);
  const [status, setStatus] = useState("loading");

  const reload = useCallback(async () => {
    try {
      const data = await api.get("/api/section");
      setClasses(data.subjects);
      setStatus("ready");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const value = useMemo(() => ({ classes, status, reload }), [classes, status, reload]);
  return <ClassesContext.Provider value={value}>{children}</ClassesContext.Provider>;
}
