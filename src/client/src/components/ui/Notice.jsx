import { TriangleAlert } from "lucide-react";

/** A reminder on the page that never blocks the person. `action` is a link or a button. */
export default function Notice({ title, children, action }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-2xl bg-warn-tint px-4 py-3 text-warn">
      <TriangleAlert size={22} aria-hidden="true" className="shrink-0 self-start sm:self-center" />
      <p className="min-w-56 flex-1"><strong className="font-semibold">{title}</strong> {children}</p>
      {action}
    </div>
  );
}
