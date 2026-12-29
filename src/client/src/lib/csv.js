/** Reads CSV files, and makes the one for students. */

const COLUMNS = ["student_id", "first_name", "last_name", "email", "program", "year_level"];
// Other names that people use for the same column
const FIELDS = {
  student_id: "student_number", student_number: "student_number", id: "student_number", id_number: "student_number",
  first_name: "first_name", firstname: "first_name", last_name: "last_name", lastname: "last_name",
  email: "email", school_email: "email", program: "program_code", program_code: "program_code", course: "program_code",
  year_level: "year_level", year: "year_level",
};

/**
 * The text of a file. "CSV" in Excel on Windows is not UTF-8, and would show Peña as Pe?a. "CSV UTF-8" is.
 */
export async function readText(file) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

/** Split one CSV line. Values may be in quotes. */
function splitLine(line) {
  return [...`,${line}`.matchAll(/,(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(([, quoted, plain]) => (quoted?.replaceAll('""', '"') ?? plain).trim());
}

/** The rows that are not empty: [{ line, cells }], where line is the row in Excel. */
function readLines(text) {
  // Excel adds an invisible mark at the start of the file
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).map((line, index) => ({ line: index + 1, cells: splitLine(line) }))
    .filter(({ cells }) => cells.some(Boolean));
  if (lines.length === 0) throw new Error("This file is empty.");
  return lines;
}

/** Any table with column names in the first row: { columns, rows: [{ line, values }] } */
export function readTable(text) {
  const [header, ...rows] = readLines(text);
  const columns = header.cells.map((name) => name.toLowerCase());
  return { columns, rows: rows.map(({ line, cells }) => ({ line, values: Object.fromEntries(columns.map((name, index) => [name, cells[index] ?? ""])) })) };
}

/**
 * Read the students of a CSV file: [{ line, values }], where line is the row in Excel. Only
 * student_id is needed. Throws an error that says what to fix.
 */
export function readStudents(text) {
  const [header, ...rows] = readLines(text);
  const fields = header.cells.map((name) => FIELDS[name.toLowerCase().replace(/[\s-]+/g, "_")]);
  if (!fields.includes("student_number")) throw new Error("The first row needs a column named student_id. Use the template to be sure.");
  if (rows.length === 0) throw new Error("There are no students under the first row.");
  return rows.map(({ line, cells }) => {
    const values = { student_number: "", first_name: "", last_name: "", email: "", program_code: "", year_level: "" };
    fields.forEach((field, index) => {
      if (field) values[field] = cells[index] ?? "";
    });
    return { line, values };
  });
}

/** Only the column names, so nobody imports an example by mistake. The mark lets Excel read names like Peña. */
export const TEMPLATE = `\uFEFF${COLUMNS.join(",")}\r\n`;
