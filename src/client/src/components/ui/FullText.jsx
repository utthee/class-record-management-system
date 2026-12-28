import { Tooltip } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { cn } from "../../lib/cn";

/**
 * Text with at most some lines, set with line-clamp in `className`. If a part is cut off, all of it shows on hover and on
 * keyboard focus. Text that fits is not a stop for the keyboard.
 */
export default function FullText({ text, className }) {
  const ref = useRef(null);
  const [isCut, setIsCut] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const isScrolling = useRef(false);
  useEffect(() => {
    const element = ref.current;
    const check = () => setIsCut(element.scrollHeight > element.clientHeight + 1 || element.scrollWidth > element.clientWidth + 1);
    const observer = new ResizeObserver(check);
    observer.observe(element);
    return () => observer.disconnect();
  }, [text]);

  /** In a table, columns that stay in place may cover it. The scroll-margin in className says how much. */
  const scrollToIt = () => {
    isScrolling.current = true;
    ref.current.scrollIntoView({ block: "nearest", inline: "nearest" });
    setTimeout(() => { isScrolling.current = false; }, 100);
  };
  // The tooltip closes when its table scrolls, but not because of the scroll above
  const change = (next) => (next || !isScrolling.current) && setIsOpen(next);

  const content = <span ref={ref} onFocus={scrollToIt} tabIndex={isCut ? 0 : undefined} className={cn("wrap-anywhere focus-visible:-outline-offset-2", className)}>{text}</span>;
  return (
    <Tooltip.Provider delayDuration={200}>
      <Tooltip.Root open={isCut && isOpen} onOpenChange={change}>
        <Tooltip.Trigger asChild>{content}</Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content sideOffset={6} collisionPadding={12} className="z-50 max-w-72 rounded-xl bg-ink px-3 py-2 text-sm font-semibold wrap-anywhere text-white shadow-xl">
            {text}
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}
