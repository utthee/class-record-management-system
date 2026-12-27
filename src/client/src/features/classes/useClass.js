import { useOutletContext } from "react-router-dom";

/** For the class tabs: { section, details, reloadDetails }. section and details are both the class. */
export const useClass = () => useOutletContext();
