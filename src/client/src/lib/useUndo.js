import { useCallback, useEffect, useRef } from "react";
import { toast } from "sonner";

/**
 * Messages with an Undo button: returns showUndo(message, undo). They are gone once the page is left, or once `book` or
 * `place` is another one, such as another class day. So Undo is only there for what is on the screen.
 */
export function useUndo(book, place = null) {
  const shown = useRef([]);
  useEffect(() => () => {
    shown.current.forEach((id) => toast.dismiss(id));
    shown.current = [];
  }, [book, place]);
  return useCallback((message, undo) => {
    shown.current.push(toast(message, { duration: 15000, action: { label: "Undo", onClick: undo } }));
  }, []);
}
