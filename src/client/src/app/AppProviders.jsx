import { useMemo } from "react";
import { api } from "../api/client";
import { withCovers } from "../lib/covers";
import { useApi } from "../lib/useApi";
import { SessionContext } from "./sessionContext";

export default function AppProviders({ user, signOut, children }) {
  const classes = useApi("classes", async () => withCovers((await api.get("/api/section")).subjects));
  const value = useMemo(() => ({ user, signOut, classes }), [user, signOut, classes]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
