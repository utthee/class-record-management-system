import { CloudCheck, CloudOff, LoaderCircle, PencilLine } from "lucide-react";
import { useSyncExternalStore } from "react";
import { cn } from "../../lib/cn";

const scores = (count) => `${count} ${count === 1 ? "score" : "scores"}`;

function describe({ saving, failed, invalid, typing }) {
  if (failed) return { icon: CloudOff, text: `${scores(failed)} not saved`, style: "bg-bad-tint text-bad" };
  if (saving) return { icon: LoaderCircle, text: `Saving ${scores(saving)}…`, style: "bg-ground text-ink", spins: true };
  if (invalid) return { icon: CloudOff, text: `${scores(invalid)} to fix`, style: "bg-bad-tint text-bad" };
  if (typing) return { icon: PencilLine, text: "Typing…", style: "bg-ground text-ink" };
  return { icon: CloudCheck, text: "All scores saved", style: "bg-good-tint text-good" };
}

export default function SaveStatus({ book, onReview }) {
  const summary = useSyncExternalStore(book.subscribe, book.getSummary);
  const { icon: Icon, text, style, spins } = describe(summary);
  const canRetry = summary.failed > 0;
  const action = "min-h-11 rounded-full px-3 font-bold underline underline-offset-4 hover:bg-white/60";

  return (
    <div className={cn("flex min-h-11 items-center rounded-full pr-1 pl-4 font-semibold", style)}>
      <span role="status" className="flex items-center gap-2 pr-3">
        <Icon size={20} aria-hidden="true" className={cn(spins && "animate-spin")} />
        {text}
      </span>
      {canRetry && <button type="button" className={action} onClick={() => book.retryAll()}>Retry</button>}
      {!canRetry && !summary.saving && summary.invalid > 0 && <button type="button" className={action} onClick={onReview}>Show</button>}
    </div>
  );
}
