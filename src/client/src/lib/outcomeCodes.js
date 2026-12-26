const MAX_LENGTH = 10;

/** The code after the last one: PO2 after PO1, or SO-04 after SO-03. Starts with PO1. */
export function nextOutcomeCode(codes) {
  const used = new Set(codes.map((code) => code.trim().toUpperCase()));
  const numbered = codes.map((code) => code.trim().match(/^(.*?)(\d+)$/)).filter(Boolean);
  const [, prefix, digits] = numbered.at(-1) ?? [null, "PO", "0"];
  let number = Number(digits);
  let next;
  do {
    number += 1;
    next = prefix + String(number).padStart(digits.length, "0");
  } while (used.has(next.toUpperCase()));
  return next.length <= MAX_LENGTH ? next : "";
}
