import assert from "node:assert/strict";
import { test } from "node:test";

import { classLine, courseBody, courseErrors, defaultErrors, findCourses, linkedOutcomes, readYear } from "./courses.js";

const courses = [
  { id: 1, code: "MAT101", name: "Math for CCC students" }, { id: 2, code: "CCC101", name: "Programming 1" }, { id: 3, code: "CCC102", name: null },
];
const values = (changes) => ({ isNewCourse: false, courseId: null, courseCode: "", courseName: "", ...changes });
const wrong = (changes) => Object.entries(courseErrors(values(changes), courses)).filter(([, message]) => message).map(([field]) => field);

test("finds courses by code or name, with codes first", () => {
  assert.deepEqual(findCourses(courses, " ccc ").shown.map(({ id }) => id), [2, 3, 1]);
  assert.deepEqual(findCourses(courses, "prog 1").shown.map(({ id }) => id), [2]);
  assert.deepEqual(findCourses(courses, "x"), { shown: [], more: 0 });
  const many = Array.from({ length: 20 }, (_, id) => ({ id, code: `C${id}`, name: "N" }));
  assert.deepEqual([findCourses(many, "").shown.length, findCourses(many, "").more], [8, 12]);
});

test("needs a course from the list, or a new one that is not in it", () => {
  assert.deepEqual(wrong({}), ["courseId"]);
  assert.deepEqual(wrong({ courseId: 2 }), []);
  assert.deepEqual(wrong({ courseId: 3 }), ["courseName"]); // an admin has not chosen its name yet
  assert.deepEqual(wrong({ courseId: 3, courseName: "Programming 2" }), []);
  assert.deepEqual(wrong({ isNewCourse: true }), ["courseCode", "courseName"]);
  assert.deepEqual(wrong({ isNewCourse: true, courseCode: " ccc101 ", courseName: "X" }), ["courseCode"]);
  assert.deepEqual(wrong({ isNewCourse: true, courseCode: "BIO1", courseName: "Biology" }), []);
});

test("sends the ID or the new course, never both", () => {
  assert.deepEqual(courseBody(values({ courseId: 2, courseCode: "OLD" })), { course_id: 2, course_name: null });
  assert.deepEqual(courseBody(values({ courseId: 2, isNewCourse: true, courseCode: " BIO1 ", courseName: " Biology " })), { new_course: { code: "BIO1", name: "Biology" } });
});

test("reads the year of a curriculum", () => {
  assert.equal(readYear(" 2023 "), 2023);
  for (const text of ["", "23", "1900", "2101", "2023-2024", "abcd"]) assert.equal(readYear(text), undefined, text);
});

test("shows where a default learning outcome is linked", () => {
  const groups = [{ code: "GE", outcomes: [{ id: 1, code: "GEO1" }] }, { code: "BSCS", outcomes: [{ id: 2, code: "PO1" }, { id: 3, code: "PO3" }] }];
  assert.equal(linkedOutcomes(groups, []), "Not linked yet");
  assert.equal(linkedOutcomes(groups, [3, 1, 2]), "Linked to GE GEO1; BSCS PO1, PO3");
  assert.equal(linkedOutcomes(groups, [2, 9]), "Linked to BSCS PO1; 1 that can't be used now");
});

test("default learning outcomes need a text, and no two are the same", () => {
  assert.deepEqual(defaultErrors([{ description: "One" }, { description: " " }, { description: " one " }]), {
    outcome0: undefined, outcome1: "Describe this outcome, or remove it", outcome2: "This is the same as another outcome",
  });
});

test("names a class with its teacher", () => {
  const item = { section_code: "A", academic_year: "2026-2027", semester: "1st Semester", teacher: "Ana Cruz" };
  assert.match(classLine(item), /^Section A, .*2026–2027, by Ana Cruz$/);
  assert.match(classLine({ ...item, is_deleted: true }), /\(deleted\)$/);
});
