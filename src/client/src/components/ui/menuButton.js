/**
 * The button of the menu that was used last. A menu closes when a dialog opens from it, so the dialog
 * could not know where the keyboard came from.
 */
let button = null;

export const rememberMenuButton = (element) => {
  button = element;
};

/** Only once, so a dialog that opens later in another way does not use it. */
export function takeMenuButton() {
  const last = button;
  button = null;
  return last;
}
