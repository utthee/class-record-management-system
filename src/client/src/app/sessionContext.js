import { createContext, useContext } from "react";

/** { user, classes: { data, error, isLoading, reload } } */
export const SessionContext = createContext(null);
export const useSession = () => useContext(SessionContext);

/** Drafts of one account are never shown to another. */
export const useDraftOwner = () => useContext(SessionContext)?.user.id;
