/** Split one CSV line. Values may be in quotes. */
function splitLine(line) {
  return [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(([, quoted, plain]) => (quoted?.replaceAll('""', '"') ?? plain).trim());
}

/** Read the student_id column of a CSV file. Throws an error that says what to fix. */
export function readStudentIds(text) {
  // Excel adds an invisible mark at the start of the file
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter((line) => line.replaceAll(",", "").trim() !== "");
  if (lines.length === 0) throw new Error("This file is empty.");

  const column = splitLine(lines[0]).findIndex((name) => name.toLowerCase() === "student_id");
  if (column === -1) throw new Error("The first row needs a column named student_id.");

  const ids = lines.slice(1).map((line) => splitLine(line)[column] ?? "").filter(Boolean);
  if (ids.length === 0) throw new Error("There are no student IDs under student_id.");
  return [...new Set(ids)];
}
