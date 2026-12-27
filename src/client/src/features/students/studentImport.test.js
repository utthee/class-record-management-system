import assert from "node:assert/strict";
import { test } from "node:test";

import { countProblems, groupRows, rowName, withResults } from "./studentImport.js";

const row = (id, result, more = {}) => ({ values: { student_number: id, first_name: "", last_name: "" }, result, ...more });
const twin = { student_number: "9", first_name: "A", last_name: "B" };

test("a possible duplicate waits for a decision", () => {
  const rows = [
    row("1", { status: "new", similar: [] }), row("2", { status: "new", similar: [twin] }), row("3", { status: "new", similar: [twin] }, { isConfirmed: true }),
    row("4", { status: "error", errors: {} }), row("5", { status: "error", errors: {} }, { isSkipped: true }), row("6", { status: "existing", student: twin }),
  ];
  const groups = groupRows(rows);
  assert.deepEqual(Object.fromEntries(Object.entries(groups).map(([name, list]) => [name, list.map(({ values }) => values.student_number)])), {
    new: ["1", "3"], similar: ["2"], error: ["4"], skipped: ["5"], existing: ["6"],
  });
  assert.equal(countProblems(groups), 2);
  assert.equal(countProblems({}), 0);
});

test("answers go to the rows that were sent", () => {
  const rows = [row("1"), row("2", undefined, { isSkipped: true }), row("3")];
  assert.deepEqual(withResults(rows, ["a", "b"]).map(({ result }) => result), ["a", undefined, "b"]);
});

test("shows the saved name of an existing student, not the one in the file", () => {
  assert.equal(rowName({ values: { first_name: "Wrong", last_name: "Name" }, result: { student: twin } }), "A B");
  assert.equal(rowName({ values: { first_name: "", last_name: "Cruz" }, result: { status: "error" } }), "Cruz");
  assert.equal(rowName({ values: { first_name: "", last_name: "" } }), "No name");
});
