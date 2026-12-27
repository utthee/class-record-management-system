import { ExternalLink } from "lucide-react";

/** The official page that something was imported from. */
export default function SourceLink({ url, children = "Official source" }) {
  if (!url) return null;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-maroon underline underline-offset-4">
      {children}<ExternalLink size={16} aria-hidden="true" className="shrink-0" /><span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}
