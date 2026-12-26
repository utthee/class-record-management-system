import { cn } from "../../lib/cn";
import { hash } from "../../lib/covers";

const TINTS = [
  "bg-[#fbe3e4] text-[#7d1419]",
  "bg-[#d8efed] text-[#064744]",
  "bg-[#e5e4f8] text-[#27256b]",
  "bg-[#fbe6d3] text-[#6b2f02]",
  "bg-[#dcefe1] text-[#184526]",
  "bg-[#f4e0f1] text-[#50124a]",
  "bg-[#dceaf7] text-[#0e3a66]",
];

/** Initials in a circle. The name must also be shown as text next to it. */
export default function Avatar({ firstName, lastName, className = "size-10 text-sm" }) {
  const initials = `${firstName?.[0] ?? ""}${lastName?.[0] ?? ""}`.toUpperCase();
  return (
    <span
      aria-hidden="true"
      className={cn(
        "grid shrink-0 place-items-center rounded-full font-bold select-none",
        TINTS[hash(`${firstName} ${lastName}`) % TINTS.length],
        className,
      )}
    >
      {initials}
    </span>
  );
}
