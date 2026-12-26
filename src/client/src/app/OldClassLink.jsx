import { Navigate, useParams } from "react-router-dom";
import { classUrl } from "../lib/classes";

/** Addresses from before the redesign, so old bookmarks still work. */
export default function OldClassLink({ tab }) {
  const { year, semester, section, subject } = useParams();
  const item = { academic_year: year, semester, section_code: section, subject_code: subject };
  return <Navigate to={classUrl(item, tab)} replace />;
}
