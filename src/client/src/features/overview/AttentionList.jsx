import { ChevronRight, CircleCheck, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";
import { SHOWN } from "./overview";

const line = "min-h-12 border-t border-warn/15 px-4 hover:bg-warn/10 focus-visible:-outline-offset-3 focus-visible:shadow-none sm:pl-13";

function Item({ item: { title, text, to, action } }) {
  return (
    <li>
      <Link to={to} className={cn(line, "group flex items-center gap-3 py-2")}>
        <span className="min-w-0 flex-1 wrap-anywhere sm:flex sm:flex-wrap sm:gap-x-3"><strong className="block font-semibold">{title}</strong><span className="block text-ink-soft">{text}</span></span>
        <span className="hidden shrink-0 font-semibold text-warn group-hover:underline sm:inline">{action}</span>
        <ChevronRight size={20} aria-hidden="true" className="shrink-0 text-warn" />
      </Link>
    </li>
  );
}

/** What the teacher should look at. Every line opens the place where it can be fixed. */
export default function AttentionList({ items }) {
  const [isOpen, setIsOpen] = useState(false);
  const listRef = useRef(null);
  // The button is gone then, so the keyboard goes on with the first new line
  useEffect(() => {
    if (isOpen) listRef.current?.querySelectorAll("a")[SHOWN]?.focus();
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
    <section className="overflow-hidden rounded-2xl bg-warn-tint">
      <h2 className="flex items-center gap-3 px-4 pt-3 pb-2 text-lg font-bold text-warn">
        <TriangleAlert size={22} aria-hidden="true" className="shrink-0" />Needs attention
      </h2>
      <ul ref={listRef}>
        {items.slice(0, items.length - hidden).map((item) => <Item key={item.key} item={item} />)}
      </ul>
      {hidden > 0 && <button type="button" onClick={() => setIsOpen(true)} className={cn(line, "w-full text-left font-semibold text-warn")}>Show {hidden} more</button>}
    </section>
  );
}
