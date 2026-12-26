import { ArrowLeft, RotateCcw, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button from "../../components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { shortDate } from "../../lib/changeLog";
import { classUrl, termLabel } from "../../lib/classes";
import { count } from "../../lib/programOutcomes";
import { useApi } from "../../lib/useApi";
import { restoreClass } from "./restoreClass";

export default function DeletedClassesPage() {
  const { classes } = useSession();
  const [restoring, setRestoring] = useState(null);
  const { data, error, isLoading, reload } = useApi("deleted-classes", async () => (await api.get("/api/section/deleted")).classes);

  useEffect(() => {
    document.title = "Deleted classes | Class Record System";
  }, []);

  const restore = async (item) => {
    setRestoring(classUrl(item));
    try {
      await restoreClass(item, classes);
    } catch (e) {
      toast.error(e.message);
    }
    await reload();
    setRestoring(null);
  };

  return (
    <div className="mx-auto max-w-5xl px-5 py-8 sm:px-10 sm:py-12">
      <Link to="/dashboard" className="-ml-2 inline-flex min-h-11 items-center gap-2 rounded-xl px-2 font-semibold text-maroon hover:bg-hover">
        <ArrowLeft size={20} aria-hidden="true" />
        Your classes
      </Link>
      <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Deleted classes</h1>
      <p className="mt-2 max-w-prose text-ink-soft">Nothing here is lost. A restored class has the same students, assessments, scores and grades as before.</p>

      {isLoading && <div className="mt-6 space-y-3"><Skeleton count={3} className="h-20" label="Loading deleted classes" /></div>}
      {error && <ErrorState message={error.message} onRetry={reload} />}
      {data?.length === 0 && <EmptyState icon={Trash2} title="No deleted classes" text="Classes you delete will be listed here." />}
      <ul className="mt-4 divide-y divide-line">
        {data?.map((item) => (
          <li key={classUrl(item)} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:gap-6">
            <div className="min-w-0 flex-1">
              <h2 className="text-lg font-semibold break-words">{item.subject_name}</h2>
              <p className="break-words">{item.subject_code}, section {item.section_code}, {termLabel(item)}</p>
              <p className="text-ink-soft">
                {count(item.student_count, "student")}, {count(item.assessment_count, "assessment")}, {count(item.score_count, "score")}. Deleted on {shortDate(item.deleted_at)}.
              </p>
            </div>
            <Button icon={RotateCcw} disabled={restoring !== null} aria-label={`Restore ${item.subject_code} ${item.section_code}`} onClick={() => restore(item)} className="self-start sm:self-center">
              {restoring === classUrl(item) ? "Restoring…" : "Restore"}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
