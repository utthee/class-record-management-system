import { Check } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";

/** How to start a new class. The next step stands out, but the teacher can take any of them. */
export default function SetupSteps({ steps }) {
  const next = steps.findIndex(({ isDone }) => !isDone);
  return (
    <section>
      <h2 className="flex min-h-11 items-center text-xl font-bold">Set up this class</h2>
      <ol className="mt-3 divide-y divide-line border-y border-line">
        {steps.map(({ title, text, to, action, isDone }, index) => (
          <li key={title} aria-current={index === next ? "step" : undefined} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4">
            <span className={cn("tabular grid size-9 shrink-0 place-items-center rounded-full font-bold", isDone ? "bg-good-tint text-good" : index === next ? "bg-(--cover) text-white" : "bg-hover text-ink-soft")}>
              {isDone ? <Check size={20} role="img" aria-label="Done" /> : index + 1}
            </span>
            <div className="min-w-0 flex-1 basis-40">
              <h3 className="font-semibold">{title}</h3>
              <p className="text-ink-soft">{text}</p>
            </div>
            <Link
              to={to}
              className={cn(
                "inline-flex min-h-11 items-center rounded-full px-5 font-semibold whitespace-nowrap max-sm:ml-13",
                index === next ? "bg-maroon text-white hover:bg-maroon-deep" : "border border-line-strong hover:bg-hover",
              )}
            >
              {isDone ? "Open" : action}{isDone && <span className="sr-only">: {title}</span>}
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
