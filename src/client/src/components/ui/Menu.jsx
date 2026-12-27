import { DropdownMenu } from "radix-ui";
import { useRef } from "react";
import { cn } from "../../lib/cn";
import { rememberMenuButton } from "./menuButton";

/** items: [{ label, icon, onSelect, danger }] */
export default function Menu({ trigger, items, header, align = "end", side }) {
  const button = useRef(null);
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild ref={button}>{trigger}</DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align={align}
          side={side}
          sideOffset={6}
          collisionPadding={12}
          className="z-50 min-w-52 rounded-2xl border border-line bg-sheet p-2 shadow-xl"
        >
          {header}
          {items.map(({ label, icon: Icon, onSelect, danger }) => (
            <DropdownMenu.Item
              key={label}
              onSelect={() => {
                rememberMenuButton(button.current);
                onSelect();
              }}
              className={cn(
                "flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-3 font-medium focus-visible:-outline-offset-3 data-highlighted:bg-hover",
                danger && "text-bad",
              )}
            >
              <Icon size={20} aria-hidden="true" />
              {label}
            </DropdownMenu.Item>
          ))}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
