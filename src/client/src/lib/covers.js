/**
 * Every subject has a color and a woven band, picked from its subject code, so a
 * class looks the same everywhere. White text is readable on every base color.
 */
const PALETTE = [
  { base: "#a51d22", light: "#d9595c", dark: "#6e0f14", thread: "#f4b740" },
  { base: "#0b6b67", light: "#3aa39d", dark: "#064744", thread: "#f6c453" },
  { base: "#3f3d9e", light: "#7b79d6", dark: "#27256b", thread: "#ff9f6b" },
  { base: "#a14a06", light: "#dd8a43", dark: "#6b2f02", thread: "#ffe08a" },
  { base: "#2c6e3f", light: "#62a874", dark: "#184526", thread: "#f7d154" },
  { base: "#7c2370", light: "#b85fab", dark: "#50124a", thread: "#ffc46b" },
  { base: "#1a5b99", light: "#5a9bd6", dark: "#0e3a66", thread: "#ffcf5c" },
  { base: "#4b5563", light: "#8b96a5", dark: "#2c333d", thread: "#f3b95f" },
];

export function hash(text) {
  let value = 2166136261;
  for (const char of text) value = Math.imul(value ^ char.codePointAt(0), 16777619);
  return value >>> 0;
}

/**
 * Add a cover to each class. Colors only repeat once a teacher has more subjects
 * than there are colors. Older classes pick first, so theirs never change.
 */
export function withCovers(classes) {
  const oldestFirst = [...classes].sort(
    (a, b) => a.academic_year.localeCompare(b.academic_year) || a.subject_code.localeCompare(b.subject_code),
  );
  const covers = new Map();
  let free = new Set(PALETTE.keys());
  for (const { subject_code } of oldestFirst) {
    if (covers.has(subject_code)) continue;
    if (free.size === 0) free = new Set(PALETTE.keys());
    const seed = hash(subject_code);
    let index = seed % PALETTE.length;
    while (!free.has(index)) index = (index + 1) % PALETTE.length;
    free.delete(index);
    covers.set(subject_code, { ...PALETTE[index], seed });
  }
  return classes.map((item) => ({ ...item, cover: covers.get(item.subject_code) }));
}

/** The app's own colors, for the login page. */
export const APP_COVER = { ...PALETTE[0], seed: 20262027 };

/** Used until the class list has loaded. */
export const PLAIN_COVER = { ...PALETTE.at(-1), seed: 1 };
