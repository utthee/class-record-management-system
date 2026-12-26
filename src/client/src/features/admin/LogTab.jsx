import { ArrowRight, History } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import Button from "../../components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { dateAndTime, describeEntry } from "../../lib/changeLog";
import { useApi } from "../../lib/useApi";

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
              <span className="break-all">{from}</span>
              <ArrowRight size={16} aria-label="changed to" role="img" className="shrink-0 text-ink-soft" />
              <span className="font-semibold break-all">{to}</span>
            </li>
          ))}
        </ul>
      </div>
    </li>
  );
}

export default function LogTab() {
  const { data, error, isLoading, reload } = useApi("admin/log", () => api.get("/api/admin/log"));
  const [older, setOlder] = useState({ entries: [], has_more: null });
  const [isLoadingMore, setIsLoadingMore] = useState(false);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={5} className="h-20" label="Loading the change log" /></div>;
  if (data.entries.length === 0) return <EmptyState icon={History} title="Nothing yet" text="Admin actions, and classes that are deleted or restored, will be listed here." />;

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
