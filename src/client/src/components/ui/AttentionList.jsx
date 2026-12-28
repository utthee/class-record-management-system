import { ChevronDown, ChevronRight, CircleCheck, TriangleAlert } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";

const SHOWN = 3; // before Show more
const box = "overflow-hidden rounded-2xl bg-warn-tint";
const line = "flex min-h-12 w-full items-center gap-3 px-4 text-left hover:bg-warn/10 focus-visible:-outline-offset-3 focus-visible:shadow-none";
const inList = "border-t border-warn/15 sm:pl-13";
const Warning = () => <TriangleAlert size={22} aria-hidden="true" className="shrink-0 text-warn" />;

/** One thing to fix. All of it can be clicked. It opens `to`, or does `onAction` on the same page. */
function Item({ item: { title, text, to, onAction, action }, isAlone = false }) {
  const Row = to ? Link : "button";
  return (
    <Row {...(to ? { to } : { type: "button", onClick: onAction })} className={cn(line, "group py-2", !isAlone && inList)}>
      {isAlone && <Warning />}
      <span className="min-w-0 flex-1 wrap-anywhere sm:flex sm:flex-wrap sm:gap-x-3"><strong className="block font-semibold">{title}</strong><span className="block text-ink-soft">{text}</span></span>
      <span className="shrink-0 font-semibold text-warn group-hover:underline max-sm:sr-only">{action}</span>
      <ChevronRight size={20} aria-hidden="true" className="shrink-0 text-warn" />
    </Row>
  );
}

/** What the teacher should look at: [{ key, title, text, action, to or onAction }], the most serious first. */
export default function AttentionList({ items }) {
  const [isOpen, setIsOpen] = useState(false);
  const listRef = useRef(null);
  // The button is gone then, so the keyboard goes on with the first new line
  useEffect(() => {
    if (isOpen) listRef.current?.querySelectorAll("a, button")[SHOWN]?.focus();
  }, [isOpen]);
  if (items.length === 0) {
    return (
      <p className="flex items-center gap-3 rounded-2xl bg-good-tint px-4 py-3 text-good">
        <CircleCheck size={22} aria-hidden="true" className="shrink-0" />
        <span><strong className="font-semibold">All caught up.</strong> Nothing needs your attention.</span>
      </p>
    );
  }
  const hidden = isOpen ? 0 : Math.max(0, items.length - SHOWN);
  return (
    <section className={box}>
      <h2 className="flex items-center gap-3 px-4 pt-3 pb-2 text-lg font-bold text-warn"><Warning />Needs attention</h2>
      <ul ref={listRef}>
        {items.slice(0, items.length - hidden).map((item) => <li key={item.key}><Item item={item} /></li>)}
      </ul>
      {hidden > 0 && <button type="button" onClick={() => setIsOpen(true)} className={cn(line, inList, "font-semibold text-warn")}>Show {hidden} more</button>}
    </section>
  );
}

/** The same in one line that opens, for a page that needs the room. One thing to fix is a line by itself. */
export function AttentionLine({ items }) {
  const [isOpen, setIsOpen] = useState(false);
  const listId = useId();
  if (items.length === 0) return null;
  return (
    <section aria-label="Needs attention" className={box}>
      {items.length === 1 ? <Item item={items[0]} isAlone /> : (
        <>
          <button type="button" aria-expanded={isOpen} aria-controls={listId} onClick={() => setIsOpen(!isOpen)} className={cn(line, "group font-semibold text-warn")}>
            <Warning />
            <span className="min-w-0 flex-1">{items.length} things need attention</span>
            <span className="group-hover:underline">{isOpen ? "Hide" : "Show"}</span>
            <ChevronDown size={20} aria-hidden="true" className={cn("shrink-0 transition-transform motion-reduce:transition-none", isOpen && "rotate-180")} />
          </button>
          <ul id={listId} hidden={!isOpen}>{items.map((item) => <li key={item.key}><Item item={item} /></li>)}</ul>
        </>
      )}
    </section>
  );
}
