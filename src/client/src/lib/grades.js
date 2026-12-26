/**
 * Compute the percentage and GWA of one student. The formula is protected by
 * grades.test.js. Do not change it without checking the recorded results.
 */
export function computeRow(row, asmts_obj) {
  const asmtValues = Object.keys(asmts_obj).map((key) =>
    Number(
      row[key]
        ? (row[key] / asmts_obj[key].max_score) * 100 * asmts_obj[key].weight
        : 0
    )
  );
  const percentage = asmtValues.reduce((a, b) => a + b, 0);

  let gwa = 5;
  if (percentage >= 98) gwa = 1.0;
  else if (percentage >= 92) gwa = 1.25;
  else if (percentage >= 86) gwa = 1.5;
  else if (percentage >= 80) gwa = 1.75;
  else if (percentage >= 74) gwa = 2.0;
  else if (percentage >= 68) gwa = 2.25;
  else if (percentage >= 62) gwa = 2.5;
  else if (percentage >= 56) gwa = 2.75;
  else if (percentage >= 50) gwa = 3.0;

  return {
    ...row,
    percentage: percentage.toFixed(2),
    gwa: gwa.toFixed(2),
  };
}

/**
 * Read a typed score. Returns { value } or { error }. A blank score is null.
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
