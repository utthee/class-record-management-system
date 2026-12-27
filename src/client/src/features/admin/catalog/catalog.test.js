import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { countKinds, describeChanges, fileKind, groupReasons, readCatalog, sortItems, typedPrograms } from "./catalog.js";

const COLLEGES = "\uFEFFcode,name,source,note\r\nCEBA,\"College of Economics, Business\",https://example.com,\r\n";

test("reads the files by their name and keeps the row of Excel", () => {
  const { files, ignored } = readCatalog([{ name: "Colleges (1).csv", text: COLLEGES }, { name: "missing.csv", text: "anything" }]);
  assert.deepEqual(files, { colleges: [{ line: 2, values: { code: "CEBA", name: "College of Economics, Business", source: "https://example.com", note: "" } }] });
  assert.deepEqual(ignored, ["missing.csv"]);
  assert.equal(fileKind("program_courses.CSV"), "program_courses");
});

test("says what is wrong with the files", () => {
  assert.throws(() => readCatalog([{ name: "students.csv", text: "a" }]), /students.csv is not a file of the catalog/);
  assert.throws(() => readCatalog([{ name: "colleges.csv", text: "code,name\nA,B" }]), /needs a column named source/);
  assert.throws(() => readCatalog([{ name: "colleges.csv", text: COLLEGES }, { name: "colleges (1).csv", text: COLLEGES }]), /two files with colleges/);
  assert.throws(() => readCatalog([{ name: "conflicts.csv", text: "a" }]), /Choose the files/);
  assert.throws(() => readCatalog([{ name: "colleges.csv", text: "" }]), /empty/);
});

test("reads the files of the project", () => {
  const names = ["colleges", "departments", "programs", "courses", "program_courses", "outcomes", "conflicts", "missing"];
  const { files } = readCatalog(names.map((name) => ({ name: `${name}.csv`, text: readFileSync(new URL(`../../../../../../catalog/${name}.csv`, import.meta.url), "utf8") })));
  assert.equal(files.colleges.length, 7);
  assert.ok(Object.values(files).flat().every(({ values }) => values.source.startsWith("https://")));
});

test("an item waits for the difference that it needs", () => {
  const items = [
    { key: "a", kind: "programs", status: "changed", needs: [] }, { key: "b", kind: "outcomes", status: "new", needs: ["a"] }, { key: "c", kind: "courses", status: "new", needs: [] },
    { key: "d", kind: "add_outcomes", status: "changed", needs: [] }, { key: "e", kind: "courses", status: "same", needs: [] },
  ];
  const keys = (accepted) => Object.fromEntries(Object.entries(sortItems(items, new Set(accepted))).map(([name, found]) => [name, found.map(({ key }) => key)]));
  assert.deepEqual(keys([]), { added: ["c"], waiting: ["b"], changed: [] });
  assert.deepEqual(keys(["a", "d"]), { added: ["b", "c"], waiting: [], changed: ["a"] });
  assert.equal(countKinds(items), "1 program, 2 courses, 1 outcome");
});

test("shows changes, reasons and what was typed", () => {
  assert.deepEqual(describeChanges({ is_ge: [false, true], course_name: [null, "A"] }), [{ field: "General education", from: "no", to: "yes" }, { field: "Name", from: "empty", to: "A" }]);
  assert.deepEqual(groupReasons([{ status: "left_out", reason: "x", key: 1 }, { status: "new" }, { status: "left_out", reason: "x", key: 2 }]).map(({ reason, items }) => [reason, items.length]), [["x", 2]]);
  assert.deepEqual(typedPrograms({ A: { code: " BSX " }, B: { code: " ", year: "" }, C: { year: "2019" } }), { A: { code: "BSX", year: "" }, C: { code: "", year: "2019" } });
});
