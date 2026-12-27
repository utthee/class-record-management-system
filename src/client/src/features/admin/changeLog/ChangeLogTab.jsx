import { ArrowRight, History } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../../api/client";
import Button from "../../../components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "../../../components/ui/States";
import { cn } from "../../../lib/cn";
import { dateAndTime } from "../../../lib/dates";
import { useApi } from "../../../lib/useApi";
import { describeEntry } from "./changeLog";

/** Long lists stay closed, so the other entries are easy to find. */
function Value({ children, className }) {
  if (children.length <= 200) return <span className={cn("break-all", className)}>{children}</span>;
  return (
    <details className={cn("min-w-0", className)}>
      <summary className="min-h-9 font-semibold underline underline-offset-4">{children.slice(0, 60)}… Show all</summary>
      <span className="break-words">{children}</span>
    </details>
  );
}

function Entry({ entry }) {
  const { title, target, who, changes } = describeEntry(entry);
  return (
    <li className="py-5 md:grid md:grid-cols-[11rem_minmax(0,1fr)] md:gap-6">
      <time dateTime={new Date(entry.changed_at).toISOString()} className="text-ink-soft">{dateAndTime(entry.changed_at)}</time>
      <div className="min-w-0">
        <h2 className="text-lg font-semibold break-words">{title} {target}</h2>
        <p className="break-words text-ink-soft">By {who}</p>
        <ul className="mt-2 space-y-1">
          {changes.map(({ field, from, to }) => (
            <li key={field} className="flex flex-wrap items-center gap-x-2">
              <span className="text-ink-soft">{field}:</span>
              <Value>{from}</Value>
              <ArrowRight size={16} aria-label="changed to" role="img" className="shrink-0 text-ink-soft" />
              <Value className="font-semibold">{to}</Value>
            </li>
          ))}
        </ul>
      </div>
    </li>
  );
}

export default function ChangeLogTab() {
  const { data, error, isLoading, reload } = useApi("admin/log", () => api.get("/api/admin/log"));
  const [older, setOlder] = useState({ entries: [], has_more: null });
  const [isLoadingMore, setIsLoadingMore] = useState(false);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={5} className="h-20" label="Loading the change log" /></div>;
  if (data.entries.length === 0) return <EmptyState icon={History} title="Nothing yet" text="Admin actions, and changes to students and classes, will be listed here." />;

  const entries = [...data.entries, ...older.entries];
  const loadMore = async () => {
    setIsLoadingMore(true);
    try {
      const page = await api.get("/api/admin/log", { before: entries.at(-1).id });
      setOlder({ entries: [...older.entries, ...page.entries], has_more: page.has_more });
    } catch (e) {
      toast.error(e.message);
    }
    setIsLoadingMore(false);
  };
  return (
    <>
      <p className="text-ink-soft">The newest changes come first. Nobody can edit or delete them.</p>
      <ul className="mt-2 divide-y divide-line">{entries.map((entry) => <Entry key={entry.id} entry={entry} />)}</ul>
      {(older.has_more ?? data.has_more) && (
        <Button className="mt-4" disabled={isLoadingMore} onClick={loadMore}>{isLoadingMore ? "Loading…" : "Show older changes"}</Button>
      )}
    </>
  );
}
