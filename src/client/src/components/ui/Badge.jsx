import { cn } from "../../lib/cn";

export default function Badge({ tone = "bg-hover text-ink-soft", children }) {
  return <span className={cn("rounded-full px-3 py-1 text-sm font-semibold whitespace-nowrap", tone)}>{children}</span>;
}
