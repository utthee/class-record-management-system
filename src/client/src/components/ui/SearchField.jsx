import { Search } from "lucide-react";
import { cn } from "../../lib/cn";

export default function SearchField({ label, value, onChange, className, ...props }) {
  return (
    <label className={cn("relative block", className)}>
      <span className="sr-only">{label}</span>
      <Search size={20} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-4 -translate-y-1/2 text-ink-soft" />
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={label}
        className="h-11 w-full rounded-full border border-line-strong bg-sheet pr-4 pl-11 placeholder:text-ink-soft aria-invalid:border-bad"
        {...props}
      />
    </label>
  );
}
