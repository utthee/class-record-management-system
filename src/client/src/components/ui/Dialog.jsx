import { X } from "lucide-react";
import { Dialog as Radix } from "radix-ui";
import { useRef } from "react";
import { IconButton } from "./Button";
import { takeMenuButton } from "./menuButton";

/** Start in the first field, or on the first button at the bottom if there are no fields. */
function focusFirst(event) {
  const target = event.currentTarget.querySelector("form :is(input, textarea, [role=combobox])") ?? event.currentTarget.querySelector("[data-footer] button");
  if (!target) return;
  event.preventDefault();
  target.focus();
}

/** `footer` holds the buttons. On phones the dialog sits at the bottom of the screen. */
export default function Dialog({ open, onClose, title, description, footer, children }) {
  const opener = useRef(null);
  const start = (event) => {
    const menuButton = takeMenuButton();
    const { activeElement } = document;
    // A menu is closing or already gone, so its button opened this
    opener.current = activeElement === document.body || activeElement.closest("[role=menu]") ? menuButton : activeElement;
    focusFirst(event);
  };
  /** Back to the button that opened this, if it is still on the page. */
  const finish = (event) => {
    if (!opener.current?.isConnected) return;
    event.preventDefault();
    opener.current.focus();
  };

  return (
    <Radix.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Radix.Portal>
        <Radix.Overlay data-overlay="" className="fixed inset-0 z-50 bg-ink/50" />
        <Radix.Content
          onOpenAutoFocus={start}
          onCloseAutoFocus={finish}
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
