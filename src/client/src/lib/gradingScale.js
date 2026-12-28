/**
 * Grading scales on the screen. A scale is a list with the lowest percentage of each passing
 * grade, from best to worst. Flask checks every scale again and computes every grade.
 */

export const PASSING_GRADES = ["1.00", "1.25", "1.50", "1.75", "2.00", "2.25", "2.50", "2.75", "3.00"];
export const FAILING_GRADE = "5.00";

/** The percentages that each grade has: [{ grade, text: "92 to 97.99" }]. The last one is 5.00. */
export function rangesOf(minimums) {
  const ranges = minimums.map((lowest, index) => {
    if (index === 0) return `${lowest} and up`;
    // In hundredths, because 98 - 0.01 is not exactly 97.99 for a computer
    const highest = (Math.round(minimums[index - 1] * 100) - 1) / 100;
    return highest === lowest ? String(lowest) : `${lowest} to ${highest}`;
  });
  return [...PASSING_GRADES.map((grade, index) => ({ grade, text: ranges[index] })), { grade: FAILING_GRADE, text: `Below ${minimums.at(-1)}` }];
}

/** The lowest percentage that passes, as it was set: "50%", or "49.50%" if it is not a whole number. */
export function passingFrom(minimums) {
  const lowest = minimums.at(-1);
  return `${Number.isInteger(lowest) ? lowest : lowest.toFixed(2)}%`;
}

/** The whole scale in one line, for emails without styles. */
export const scaleInWords = (minimums) => rangesOf(minimums).map(({ grade, text }) => `${grade}: ${text}`).join("; ");

/** What is typed in the form: { "1.00": "98", … } */
export const toValues = (minimums) => Object.fromEntries(PASSING_GRADES.map((grade, index) => [grade, String(minimums[index])]));

export const toMinimums = (values) => PASSING_GRADES.map((grade) => Number(values[grade].trim()));

/** { [grade]: message } for what has to be fixed. Flask has the same rules. */
export function scaleErrors(values) {
  const errors = {};
  let better = null; // the closest better grade with a usable number
  for (const grade of PASSING_GRADES) {
    const text = values[grade].trim();
    const number = Number(text);
    if (!/^(\d+\.?\d*|\.\d+)$/.test(text) || number > 100) {
      errors[grade] = "Enter a number from 0 to 100";
      better = null;
      continue;
    }
    if (/\.\d{3,}$/.test(text)) errors[grade] = "Use up to two decimals";
    else if (number === 0) errors[grade] = `Must be above 0, because ${FAILING_GRADE} starts there`;
    else if (better && number >= better.number) errors[grade] = `Must be lower than ${better.number}, where ${better.grade} starts`;
    better = { grade, number };
  }
  return errors;
}

/** What a scale is called, or null for the normal one. */
export const SCALE_LABELS = { custom: "Custom scale", earlier: "Earlier school default", default: "School default" };
