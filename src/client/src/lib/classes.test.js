import assert from "node:assert/strict";
import { test } from "node:test";

import { classApi, classUrl, currentTerm, groupClassesByTerm, oldClassQuery, readId } from "./classes.js";

const item = (academic_year, semester, course_code, section_code = "CS3") => ({
  academic_year, semester, course_code, section_code,
});

test("puts the newest term first and sorts classes by code", () => {
  const groups = groupClassesByTerm([
    item("2025-2026", "2nd Semester", "CS101"),
    item("2026-2027", "1st Semester", "CS102"),
    item("2025-2026", "Summer Term", "CS103"),
    item("2026-2027", "1st Semester", "CS101", "CS4"),
    item("2026-2027", "1st Semester", "CS101", "CS3"),
  ]);
  assert.deepEqual(groups.map((g) => g.key), [
    "2026-2027 1st Semester", "2025-2026 Summer Term", "2025-2026 2nd Semester",
  ]);
  assert.deepEqual(groups[0].classes.map((c) => `${c.course_code} ${c.section_code}`), [
    "CS101 CS3", "CS101 CS4", "CS102 CS3",
  ]);
});

test("class addresses use the ID", () => {
  assert.equal(classUrl({ id: 123, section_code: "A/B #1" }, "people"), "/classes/123/people");
  assert.equal(classUrl({ id: 7 }), "/classes/7/grades");
  assert.equal(classApi({ id: 7 }), "/api/classes/7");
  assert.equal(classApi({ id: 7 }, "scores"), "/api/classes/7/scores");
});

test("only accepts an ID that can exist", () => {
  assert.equal(readId("12"), 12);
  for (const text of ["", undefined, "0", "-1", "1.5", "2026-2027", "12abc", "99999999999"]) assert.equal(readId(text), null, text);
});

test("old addresses become a question for Flask", () => {
  assert.deepEqual(oldClassQuery({ year: "2026-2027", semester: "3", section: "A/B #1", subject: "CS 1%", "*": "people" }), {
    academic_year: "2026-2027", semester: "3", section_code: "A/B #1", course_code: "CS 1%",
  });
});

test("knows the current term on the first and last day of each one", () => {
  const term = (...date) => Object.values(currentTerm(new Date(...date))).join(" ");
  assert.equal(term(2026, 7, 1), "2026-2027 1st Semester");
  assert.equal(term(2026, 11, 31, 23, 59), "2026-2027 1st Semester");
  assert.equal(term(2027, 0, 1), "2026-2027 2nd Semester");
  assert.equal(term(2027, 4, 31), "2026-2027 2nd Semester");
  assert.equal(term(2027, 5, 1), "2026-2027 Summer Term");
  assert.equal(term(2027, 6, 31), "2026-2027 Summer Term");
});
