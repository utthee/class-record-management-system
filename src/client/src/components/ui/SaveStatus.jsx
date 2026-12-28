import { CloudCheck, CloudOff, LoaderCircle } from "lucide-react";
import { useSyncExternalStore } from "react";
import { cn } from "../../lib/cn";
import { count } from "../../lib/count";

const GOOD = "bg-good-tint text-good";

function describe({ saving, failed, invalid, typing }, noun) {
  if (failed) return { icon: CloudOff, text: "Not saved", details: count(failed, noun), style: "bg-bad-tint text-bad" };
  if (saving) return { icon: LoaderCircle, text: "Saving", style: GOOD, spins: true };
  if (invalid) return { icon: CloudOff, text: "Not saved", details: `${count(invalid, noun)} to fix`, style: "bg-bad-tint text-bad" };
  if (typing) return { icon: LoaderCircle, text: "Saving", style: GOOD, spins: true };
  return { icon: CloudCheck, text: "Saved", style: GOOD };
}

/**
 * The same pill wherever changes are saved right away: Saving, Saved, or Not saved with Retry. `book` is a ScoreBook, an
 * AttendanceBook or a LinkBook, and `noun` is what it saves. Something typed wrong can't be sent again, so it has Show.
 */
export default function SaveStatus({ book, noun, onReview }) {
  const summary = useSyncExternalStore(book.subscribe, book.getSummary);
  const { icon: Icon, text, details, style, spins } = describe(summary, noun);
  const canRetry = summary.failed > 0;
  const action = "min-h-11 rounded-full px-3 font-bold underline underline-offset-4 hover:bg-white/60";

  return (
    <div className={cn("flex min-h-11 w-fit shrink-0 items-center rounded-full pr-1 pl-4 font-semibold", style)}>
      <span role="status" title={details} className="flex min-w-24 items-center gap-2 pr-3">
        <Icon size={20} aria-hidden="true" className={cn(spins && "animate-spin motion-reduce:animate-none")} />
        {text}{details && <span className="sr-only">: {details}</span>}
      </span>
      {canRetry && <button type="button" className={action} onClick={() => book.retryAll()}>Retry</button>}
      {!canRetry && !summary.saving && summary.invalid > 0 && <button type="button" className={action} onClick={onReview}>Show</button>}
    </div>
  );
}
