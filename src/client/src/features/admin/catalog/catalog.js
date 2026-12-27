/** The catalog of the school: reading its CSV files, and what the preview shows. */
import { count } from "../../../lib/count.js";
import { readTable } from "../../../lib/csv.js";

// The columns that each file needs. `source` is the link to the official page
const COLUMNS = {
  colleges: ["code", "name", "source"],
  departments: ["college", "name", "source"],
  programs: ["code", "name", "college", "source"],
  courses: ["code", "name", "source"],
  program_courses: ["program_name", "course", "type", "curriculum_year", "source"],
  outcomes: ["program_name", "code", "description", "source"],
};
const NOTES = ["conflicts", "missing"]; // for people to read

export const KINDS = [
  { kind: "colleges", title: "Colleges", one: "college", many: "colleges" },
  { kind: "departments", title: "Departments", one: "department", many: "departments" },
  { kind: "programs", title: "Programs", one: "program", many: "programs" },
  { kind: "courses", title: "Courses", one: "course", many: "courses" },
  { kind: "program_courses", title: "Courses of programs", one: "program link", many: "program links" },
  { kind: "outcomes", title: "Program outcomes", one: "outcome", many: "outcomes" },
];

export const CHANGE_NAMES = {
  college: "College", college_name: "Name", department_name: "Department", program_name: "Name", course_name: "Name", is_ge: "General education",
  course_type: "Type", description: "Description", outcomes: "Outcomes",
};

/** What a file has, from its name. A second download can be named "programs (1).csv". */
export const fileKind = (name) => name.toLowerCase().replace(/\.csv$/, "").replace(/\s*\(\d+\)$/, "").trim();

/** Read the chosen files: [{ name, text }] to { files: { programs: rows, ... }, ignored }. Throws an error that says what to fix. */
export function readCatalog(chosen) {
  const files = {};
  const ignored = [];
  for (const { name, text } of chosen) {
    const kind = fileKind(name);
    if (NOTES.includes(kind)) {
      ignored.push(name);
      continue;
    }
    if (!COLUMNS[kind]) throw new Error(`${name} is not a file of the catalog. The files are ${Object.keys(COLUMNS).map((file) => `${file}.csv`).join(", ")}.`);
    if (files[kind]) throw new Error(`There are two files with ${kind}. Choose one.`);
    const { columns, rows } = readTable(text);
    const missing = COLUMNS[kind].filter((column) => !columns.includes(column));
    if (missing.length > 0) throw new Error(`${name} needs a column named ${missing.join(" and ")}.`);
    files[kind] = rows;
  }
  if (Object.keys(files).length === 0) throw new Error("Choose the files with colleges, departments, programs, courses, program_courses and outcomes.");
  return { files, ignored };
}

/** "7 colleges, 1 program" for items of the preview. */
export const countKinds = (items) =>
  KINDS.map(({ kind, one, many }) => [items.filter((item) => item.kind === kind).length, one, many]).filter(([number]) => number > 0).map((parts) => count(...parts)).join(", ");

/**
 * What would be imported with the chosen differences. An item that needs a difference that was not
 * chosen waits: a program needs its name before it gets outcomes.
 */
export function sortItems(items, accepted) {
  const isReady = ({ needs }) => needs.every((key) => accepted.has(key));
  return {
    added: items.filter((item) => item.status === "new" && isReady(item)),
    waiting: items.filter((item) => item.status === "new" && !isReady(item)),
    changed: items.filter((item) => item.status === "changed" && accepted.has(item.key) && item.kind !== "add_outcomes" && isReady(item)),
  };
}

const shown = (value) => (value === null || value === "" ? "empty" : value === true ? "yes" : value === false ? "no" : String(value));
export const describeChanges = (changes) => Object.entries(changes).map(([field, [from, to]]) => ({ field: CHANGE_NAMES[field] ?? field, from: shown(from), to: shown(to) }));

/** Items that can't be imported, per reason: [{ reason, items }] */
export function groupReasons(items) {
  const groups = new Map();
  for (const item of items.filter(({ status }) => status === "left_out")) groups.set(item.reason, [...(groups.get(item.reason) ?? []), item]);
  return [...groups].map(([reason, found]) => ({ reason, items: found }));
}

/** Only what was typed, as Flask reads it. */
export const typedPrograms = (values) =>
  Object.fromEntries(Object.entries(values).map(([name, { code = "", year = "" }]) => [name, { code: code.trim(), year: year.trim() }]).filter(([, { code, year }]) => code || year));
