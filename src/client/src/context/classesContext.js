import { createContext, useContext } from "react";

export const ClassesContext = createContext(null);

/** The teacher's classes: { classes, status, reload }. status is loading, ready or error. */
export const useClasses = () => useContext(ClassesContext);
