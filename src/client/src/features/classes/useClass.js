import { useOutletContext } from "react-router-dom";

/** For the class tabs: { classInfo, details, reloadDetails }. classInfo and details are both the class. */
export const useClass = () => useOutletContext();
