import { Check, ChevronDown, ChevronUp } from "lucide-react";
import { Select as Radix } from "radix-ui";
import { cn } from "../../lib/cn";

// Radix does not allow an empty value, but "" is a normal choice here, such as "All terms"
const toKey = (value) => `:${value}`;
const scrollButton = "flex h-8 items-center justify-center text-ink-soft";

/**
 * The dropdown of the app. options: ["A", "B"] or [{ value, label }].
 * Name it with a label that points to `id`, or with `aria-label`.
 */
export default function Select({ options, value, onChange, placeholder, className = "h-11 rounded-full border-line-strong font-medium", ...props }) {
  const items = options.map((option) => (typeof option === "string" ? { value: option, label: option } : option));
  const isKnown = items.some((item) => item.value === value);
  return (
    <Radix.Root value={isKnown ? toKey(value) : ""} onValueChange={(key) => onChange(key.slice(1))}>
      <Radix.Trigger
        className={cn(
          "inline-flex max-w-full min-w-0 items-center justify-between gap-2 border bg-sheet pr-3 pl-4 text-left transition-colors hover:bg-ground data-placeholder:text-ink-soft data-[state=open]:bg-ground",
          className,
        )}
        {...props}
      >
        <span className="truncate"><Radix.Value placeholder={placeholder} /></span>
        <Radix.Icon asChild><ChevronDown size={20} className="shrink-0 text-ink-soft" /></Radix.Icon>
      </Radix.Trigger>
      <Radix.Portal>
        <Radix.Content
          position="popper"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-h-[min(24rem,var(--radix-select-content-available-height))] max-w-[calc(100vw-1.5rem)] min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-2xl border border-line bg-sheet shadow-xl"
        >
          <Radix.ScrollUpButton className={scrollButton}><ChevronUp size={20} /></Radix.ScrollUpButton>
          <Radix.Viewport className="p-2">
            {items.map((item) => (
              <Radix.Item
                key={item.value}
                value={toKey(item.value)}
                className="flex min-h-11 cursor-pointer items-center justify-between gap-4 rounded-xl px-3 py-2 font-medium select-none focus-visible:-outline-offset-3 data-highlighted:bg-hover data-[state=checked]:font-semibold data-[state=checked]:text-maroon"
              >
                <Radix.ItemText>{item.label}</Radix.ItemText>
                <Radix.ItemIndicator><Check size={20} aria-hidden="true" className="shrink-0" /></Radix.ItemIndicator>
              </Radix.Item>
            ))}
          </Radix.Viewport>
          <Radix.ScrollDownButton className={scrollButton}><ChevronDown size={20} /></Radix.ScrollDownButton>
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  );
}
