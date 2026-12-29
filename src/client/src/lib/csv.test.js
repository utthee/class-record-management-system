import assert from "node:assert/strict";
import { test } from "node:test";

import { readStudents, readText, TEMPLATE } from "./csv.js";

const ids = (text) => readStudents(text).map(({ values }) => values.student_number);

test("reads a plain list of IDs, without blank lines", () => {
  assert.deepEqual(ids("student_id\r\n2099-0001\r\n\r\n 2099-0002 \r\n"), ["2099-0001", "2099-0002"]);
});

test("reads every column in any order, and remembers the row in Excel", () => {
  assert.deepEqual(readStudents('\uFEFFLast Name,Student_ID,first-name,School Email,Course,Year,Notes\n\n"Dela Cruz, Jr.",2099-0001,Ana "A",a@x.ph,BSCS,1,x'.replace('Ana "A"', '"Ana ""A"""')), [
    { line: 3, values: { student_number: "2099-0001", first_name: 'Ana "A"', last_name: "Dela Cruz, Jr.", email: "a@x.ph", program_code: "BSCS", year_level: "1" } },
  ]);
});

test("missing values are empty, and rows without an ID are kept to be fixed", () => {
  assert.deepEqual(readStudents("student_id,first_name\n,Ana\n2099-0002").map(({ values }) => [values.student_number, values.first_name]), [["", "Ana"], ["2099-0002", ""]]);
});

test("explains what is wrong", () => {
  assert.throws(() => readStudents(""), /empty/);
  assert.throws(() => readStudents("2099-0001\n2099-0002"), /named student_id/);
  assert.throws(() => readStudents(TEMPLATE), /no students/);
});

test("the template has the columns that are read", () => {
  const [{ values }] = readStudents(`${TEMPLATE}2099-0001,Ana,Cruz,ana@g.msuiit.edu.ph,BSCS,2`);
  assert.deepEqual(values, { student_number: "2099-0001", first_name: "Ana", last_name: "Cruz", email: "ana@g.msuiit.edu.ph", program_code: "BSCS", year_level: "2" });
});

test("reads names like Peña from both kinds of CSV that Excel saves", async () => {
  const text = "student_id,last_name\n2099-0001,Peña";
  const windows = Uint8Array.from(text, (letter) => letter.charCodeAt(0));
  for (const file of [new Blob([`\uFEFF${text}`]), new Blob([text]), new Blob([windows])]) {
    assert.equal(readStudents(await readText(file))[0].values.last_name, "Peña");
  }
});
