import { useOutletContext } from "react-router-dom";

/** For the class tabs: { section, details }. section has the four values that identify the class. */
export const useClass = () => useOutletContext();
