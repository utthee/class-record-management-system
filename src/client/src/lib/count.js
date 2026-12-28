/** "1 student" or "2 students" */
export const count = (number, one, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;

const NAMES = 3; // in one line

/** "A, B and C", or "A, B, C and 4 more". */
export function inShort(names, most = NAMES) {
  const shown = names.slice(0, most);
  if (names.length > most) return `${shown.join(", ")} and ${names.length - most} more`;
  return shown.length < 2 ? shown.join("") : `${shown.slice(0, -1).join(", ")} and ${shown.at(-1)}`;
}
