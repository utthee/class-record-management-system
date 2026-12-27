import { cn } from "../../lib/cn";

/**
 * Everything below the tabs of a class or of Admin, also while it loads. Every tab uses this, so the left edge
 * and the top are in the same place everywhere. Tables that need the room are `isWide`. The rest stops at a width
 * that is easy to read, and also starts at the left.
 *
 * What has to reach the sides of the page can use -mx-(--edge). tests/test_page_layout.py compares the positions.
 */
export default function TabPage({ isWide = false, children }) {
  return (
    <div className="px-(--edge) py-6 [--edge:1.25rem] sm:py-8 sm:[--edge:2.5rem] lg:[--edge:3rem]">
      {isWide ? children : <div className="max-w-6xl">{children}</div>}
    </div>
  );
}

/** The views of one tab, such as Scores and Learning outcomes. `short` is for phones. */
export function ViewSwitch({ views, value, onChange }) {
  return (
    <div role="group" aria-label="View" className="flex rounded-full bg-ground p-1 max-sm:w-full sm:w-fit">
      {views.map(({ id, label, short }) => (
        <button
          key={id}
          type="button"
          aria-pressed={value === id}
          onClick={() => onChange(id)}
          className={cn("min-h-10 flex-auto rounded-full px-3 font-semibold whitespace-nowrap sm:px-5", value === id ? "bg-sheet text-(--cover) shadow-sm" : "text-ink-soft hover:text-ink")}
        >
          {short ? <><span className="sm:hidden">{short}</span><span className="hidden sm:inline">{label}</span></> : label}
        </button>
      ))}
    </div>
  );
}
