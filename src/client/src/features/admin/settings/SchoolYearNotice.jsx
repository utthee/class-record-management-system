import { Link } from "react-router-dom";
import { api } from "../../../api/client";
import Notice from "../../../components/ui/Notice";
import { useApi } from "../../../lib/useApi";

/** The current school year was not added yet. `hasLink` is for pages other than Settings. */
export default function SchoolYearNotice({ year, hasLink = false }) {
  return (
    <Notice
      title={`Add the school year ${year}.`}
      action={hasLink && (
        <Link to="/admin/settings" className="inline-flex min-h-11 items-center rounded-full border border-line-strong bg-sheet px-5 font-semibold text-ink hover:bg-hover">Open Settings</Link>
      )}
    >
      It is the current one, but teachers can&apos;t create classes in it yet.
    </Notice>
  );
}

/** The reminder on Home, only for admins. */
export function AdminYearReminder() {
  const { data } = useApi("admin/years", () => api.get("/api/admin/school_years"));
  return data?.is_current_missing ? <div className="mt-6"><SchoolYearNotice year={data.current_year} hasLink /></div> : null;
}
