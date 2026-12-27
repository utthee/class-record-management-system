import { Navigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import { ErrorState, Skeleton } from "../components/ui/States";
import { classUrl, oldClassQuery } from "../lib/classes";
import { useApi } from "../lib/useApi";

/**
 * Addresses from before classes had an ID, such as /classes/2026-2027/1/CS3/CCC101/grades, so old
 * bookmarks still work. Flask only finds your own classes. `tab` is for even older addresses.
 */
export default function OldClassLink({ tab }) {
  const params = useParams();
  const query = oldClassQuery(params);
  const { data, error, reload } = useApi(JSON.stringify(query), () => api.get("/api/classes/find", query));
  if (error) return <ErrorState as="h1" message={error.message} onRetry={reload} />;
  if (!data) return <div className="p-6 sm:p-10"><Skeleton className="h-80" label="Opening the class" /></div>;
  return <Navigate to={classUrl(data, tab ?? (params["*"] || "overview"))} replace />;
}
