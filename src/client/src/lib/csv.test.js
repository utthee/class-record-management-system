import assert from "node:assert/strict";
import { test } from "node:test";

import { readStudentIds } from "./csv.js";

test("reads a plain list of IDs, without repeats or blank lines", () => {
  assert.deepEqual(readStudentIds("student_id\r\n2099-0001\r\n\r\n 2099-0002 \r\n2099-0001\r\n"), ["2099-0001", "2099-0002"]);
});

test("reads files from Excel with other columns", () => {
  assert.deepEqual(readStudentIds('\uFEFFName,Student_ID\n"Cruz, Ana",2099-0001\n"Uy, Ben",2099-0002'), ["2099-0001", "2099-0002"]);
});

test("explains what is wrong", () => {
  assert.throws(() => readStudentIds(""), /empty/);
  assert.throws(() => readStudentIds("2099-0001\n2099-0002"), /named student_id/);
  assert.throws(() => readStudentIds("student_id\n,,\n"), /no student IDs/);
});
