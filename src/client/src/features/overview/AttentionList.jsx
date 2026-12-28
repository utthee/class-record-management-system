import { ChevronRight, CircleCheck, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";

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
  if (items.length === 0) {
    return (
      <p className="flex items-center gap-3 rounded-2xl bg-good-tint px-4 py-3 text-good">
        <CircleCheck size={22} aria-hidden="true" className="shrink-0" />
        <span><strong className="font-semibold">All caught up.</strong> Nothing needs your attention.</span>
      </p>
    );
  }
  const hidden = isOpen ? 0 : items.filter(({ isExtra }) => isExtra).length;
  const end = items.findIndex(({ isExtra }) => isExtra); // the button is where the hidden lines are
  return (
    <section className="overflow-hidden rounded-2xl bg-warn-tint">
      <h2 className="flex items-center gap-3 px-4 pt-3 pb-2 text-lg font-bold text-warn">
        <TriangleAlert size={22} aria-hidden="true" className="shrink-0" />Needs attention
      </h2>
      <ul>
        {(hidden > 0 ? items.slice(0, end) : items).map((item) => <Item key={item.key} item={item} />)}
        {hidden > 0 && (
          <>
            <li><button type="button" onClick={() => setIsOpen(true)} className={cn(line, "w-full text-left font-semibold text-warn")}>Show {hidden} more with missing scores</button></li>
            {items.slice(end + hidden).map((item) => <Item key={item.key} item={item} />)}
          </>
        )}
      </ul>
    </section>
  );
}
