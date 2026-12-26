import assert from "node:assert/strict";
import { test } from "node:test";

import { classPath, groupClassesByTerm } from "./groupClasses.js";

const item = (academic_year, semester, subject_code, section_code = "CS3") => ({
  academic_year, semester, subject_code, section_code,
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
  assert.deepEqual(groups[0].classes.map((c) => `${c.subject_code} ${c.section_code}`), [
    "CS101 CS3", "CS101 CS4", "CS102 CS3",
  ]);
});

test("encodes codes with special characters", () => {
  assert.equal(
    classPath(item("2026-2027", "1st Semester", "CS 1%", "A/B #1")),
    "/section/2026-2027/1st%20Semester/A%2FB%20%231/CS%201%25",
  );
});
