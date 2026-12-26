/**
 * Keeps a form that could not be saved because the login ended. It stays in this browser
 * tab, belongs to one account, and is only used once.
 */

/** Returns the values, or null. `initial` must still be the same, or the draft is outdated. */
export function readDraft(name, initial, storage = globalThis.sessionStorage) {
  try {
    const draft = JSON.parse(storage.getItem(name));
    return draft && JSON.stringify(draft.initial) === JSON.stringify(initial) ? draft.values : null;
  } catch {
    return null; // the browser may block storage
  }
}

export function saveDraft(name, initial, values, storage = globalThis.sessionStorage) {
  try {
    storage.setItem(name, JSON.stringify({ initial, values }));
  } catch {
    // Without storage, there is no draft
  }
}

export function removeDraft(name, storage = globalThis.sessionStorage) {
  try {
    storage.removeItem(name);
  } catch {
    // Nothing was stored
  }
}
