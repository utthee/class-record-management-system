import { cn } from "../../lib/cn";

/** The short name of an outcome, such as PO1. */
export default function CodeChip({ children, className = "bg-(--cover) text-white" }) {
  return <span className={cn("grid min-h-8 min-w-12 shrink-0 place-items-center rounded-lg px-2 text-sm font-bold whitespace-nowrap", className)}>{children}</span>;
}
