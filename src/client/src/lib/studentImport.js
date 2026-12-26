/** The rows of a student file while a teacher or admin looks at them. */

export const FIELD_NAMES = {
  student_id: "Student ID", first_name: "First name", last_name: "Last name", email: "Email", program_code: "Program", year_level: "Year level",
};

/**
 * Which list a row is in. `result` is the answer of Flask. A possible duplicate waits until
 * someone says that it is another person.
 */
export function groupOf({ isSkipped, isConfirmed, result }) {
  if (isSkipped) return "skipped";
  if (result.status === "new" && result.similar.length > 0 && !isConfirmed) return "similar";
  return result.status;
}

/** { [group]: rows } in the order of the file. */
export function groupRows(rows) {
  const groups = {};
  for (const row of rows) (groups[groupOf(row)] ??= []).push(row);
  return groups;
}

/** How many rows still need a decision. */
export const countProblems = (groups) => (groups.error?.length ?? 0) + (groups.similar?.length ?? 0);

/** What identifies a row on the screen, also when the file has no name. */
export function rowName({ values, result }) {
  const { first_name, last_name } = result?.student ?? values;
  return [first_name, last_name].filter(Boolean).join(" ") || "No name";
}

/** New answers of Flask for the rows that are not skipped, in the same order. */
export function withResults(rows, results) {
  const answers = [...results];
  return rows.map((row) => (row.isSkipped ? row : { ...row, result: answers.shift() }));
}
