import { X } from "lucide-react";
import { Dialog as Radix } from "radix-ui";
import { IconButton } from "./Button";

/** Start in the first field, or on the first button at the bottom if there are no fields. */
function focusFirst(event) {
  const target = event.currentTarget.querySelector("form :is(input, textarea, [role=combobox])") ?? event.currentTarget.querySelector("[data-footer] button");
  if (!target) return;
  event.preventDefault();
  target.focus();
}

/** `footer` holds the buttons. On phones the dialog sits at the bottom of the screen. */
export default function Dialog({ open, onClose, title, description, footer, children }) {
  return (
    <Radix.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Radix.Portal>
        <Radix.Overlay className="fixed inset-0 z-50 bg-ink/50" />
        <Radix.Content
          onOpenAutoFocus={focusFirst}
          className="fixed inset-x-0 bottom-0 z-50 flex max-h-[90dvh] flex-col rounded-t-3xl bg-sheet shadow-2xl sm:inset-auto sm:top-1/2 sm:left-1/2 sm:w-[min(32rem,calc(100vw-3rem))] sm:-translate-1/2 sm:rounded-3xl"
          {...(description ? {} : { "aria-describedby": undefined })}
        >
          <div className="flex items-start gap-4 py-4 pr-4 pl-6">
            <Radix.Title className="flex-1 pt-2 text-xl leading-snug font-bold">{title}</Radix.Title>
            <Radix.Close asChild>
              <IconButton icon={X} label="Close" />
            </Radix.Close>
          </div>
          <div className="overflow-y-auto px-6 pb-6">
            {description && <Radix.Description className="text-ink-soft">{description}</Radix.Description>}
            {children}
          </div>
          {footer && (
            <div data-footer="" className="flex flex-col-reverse gap-3 border-t border-line p-4 sm:flex-row sm:justify-end sm:px-6">{footer}</div>
          )}
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  );
}
