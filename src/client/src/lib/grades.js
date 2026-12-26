/**
 * Read a typed score. Returns { value } or { error }. A blank is null, which
 * means "not scored yet". Flask checks the score again and computes the grade.
 */
export function parseScore(text, maxScore) {
  const trimmed = String(text ?? "").trim();
  if (trimmed === "") return { value: null };
  if (/^-\d*\.?\d+$/.test(trimmed)) return { error: "Scores can't be negative" };
  if (!/^(\d+\.?\d*|\.\d+)$/.test(trimmed)) return { error: "Enter a number" };
  const value = Number(trimmed);
  if (value > maxScore) return { error: `Highest score is ${maxScore}` };
  return { value };
}
