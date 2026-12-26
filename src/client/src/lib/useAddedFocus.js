import { useEffect, useRef } from "react";

/**
 * Moves the cursor in a list of fields: to the new row after adding one, and to the add
 * button after removing one. Returns the refs for both.
 */
export function useAddedFocus(count) {
  const listRef = useRef(null);
  const addRef = useRef(null);
  const before = useRef(count);

  useEffect(() => {
    if (count > before.current) listRef.current?.lastElementChild.querySelector("textarea")?.focus();
    else if (count < before.current) addRef.current?.focus();
    before.current = count;
  }, [count]);

  return { listRef, addRef };
}
