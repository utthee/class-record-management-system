import { cn } from "../../lib/cn";

const VARIANTS = {
  primary: "bg-maroon text-white hover:bg-maroon-deep",
  secondary: "border border-line-strong bg-sheet text-ink hover:bg-hover",
  quiet: "text-ink hover:bg-hover",
};

export default function Button({ variant = "secondary", icon: Icon, className, children, ...props }) {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 font-semibold whitespace-nowrap transition-colors disabled:opacity-50",
        VARIANTS[variant],
        className,
      )}
      {...props}
    >
      {Icon && <Icon size={20} aria-hidden="true" />}
      {children}
    </button>
  );
}

/** A round button with only an icon. `label` is required for screen readers. */
export function IconButton({ icon: Icon, label, className, ...props }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cn("grid size-11 shrink-0 place-items-center rounded-full transition-colors hover:bg-hover", className)}
      {...props}
    >
      <Icon size={22} aria-hidden="true" />
    </button>
  );
}
