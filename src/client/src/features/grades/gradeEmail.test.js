import assert from "node:assert/strict";
import { test } from "node:test";

import { FULL_NAME, STUDENT_NOTE } from "../../lib/app.js";
import { gradeEmail } from "./gradeEmail.js";

const quiz = { title: "Rizal'S Quiz", date_given: "2026-10-01", category_id: 1, is_counted: true, share: 0.25, max_score: 50 };
const final = { title: "Final", date_given: "2026-10-02", category_id: 2, is_counted: true, share: 0.75, max_score: 100 };
const practice = { title: "Practice", date_given: "2026-10-02", category_id: 2, is_counted: false, share: 0, max_score: 10 };
const ana = {
  first_name: "Ana <b>", last_name: "Cruz", email: "ana@example.com", percentage: "80.90", final_grade: "1.75", grade_so_far: null, is_incomplete: false,
  missing: [], waiting: [], category_results: { 1: "86.00", 2: "79.20" }, "Rizal'S Quiz": 43, Final: 79.2, Practice: 5,
};
const DETAILS = {
  student: ana,
  assessments: [quiz, final, practice],
  categories: [{ id: 1, name: "Quizzes & drills", weight: 0.25, counting: "points" }, { id: 2, name: "Final exam", weight: 0.75, counting: "points" }],
  classInfo: { course_code: "CS101", section_code: "CS3", academic_year: "2026-2027", semester: "1st Semester" },
  courseName: "Programming & Design",
  minimums: [97.5, 92, 86, 80, 74, 68, 62, 56, 50],
  teacher: "Sample Teacher",
  sentOn: "December 28, 2026",
};
const emailFor = (student, more) => gradeEmail({ ...DETAILS, ...more, student: { ...ana, ...student } });
const wordsOf = (html) => html.replace(/<style>.*?<\/style>/s, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").replace("&nbsp; ", "");
const isIncomplete = { final_grade: "INC", grade_so_far: "1.50", percentage: "86.00", is_incomplete: true, Final: null, missing: ["Final"], category_results: { 1: "86.00", 2: null } };

test("has everything in this order, with escaped names", () => {
  const { to, subject, html } = emailFor();
  assert.deepEqual([to, subject], ["ana@example.com", "Grades for CS101 - CS3"]);
  assert.equal(wordsOf(html.split("<body")[1]).replace(/^[^>]*> ?/, "").trim(), [
    `${FULL_NAME} Programming &amp; Design CS101 CS3, 1st Semester, A.Y. 2026-2027`,
    "Dear Ana &lt;b&gt; Cruz,",
    "Final grade 1.75 Percentage 80.90% Status Passing",
    "Scores by category",
    "Quizzes &amp; drills 25% of grade 86.00% Rizal&#39;S Quiz 43 / 50",
    "Final exam 75% of grade 79.20% Final 79.2 / 100 Practice (Not counted) 5 / 10",
    "Grading scale. 1.00: 97.5 and up; 1.25: 92 to 97.49; 1.50: 86 to 91.99; 1.75: 80 to 85.99; 2.00: 74 to 79.99; 2.25: 68 to 73.99; 2.50: 62 to 67.99; 2.75: 56 to 61.99; 3.00: 50 to 55.99; 5.00: Below 50.",
    "Sample Teacher Sent December 28, 2026",
    "Questions about your grade? Contact your teacher.",
    STUDENT_NOTE,
  ].join(" "));
});

test("uses the status words of the app", () => {
  assert.ok(emailFor({ final_grade: "3.00" }).text.includes("Status: Passing"));
  assert.ok(emailFor({ final_grade: "5.00" }).text.includes("Status: Failed"));
  assert.ok(emailFor(isIncomplete).text.includes("Status: Incomplete"));
});

test("shows INC, then the grade so far and what is missing", () => {
  const { html, text } = emailFor(isIncomplete);
  const words = wordsOf(html);
  assert.ok(words.includes("Final grade INC Status Incomplete Grade so far: 1.50 (86.00%) Missing: Final You will get a final grade once these are scored. "), words);
  assert.ok(words.includes("Final exam 75% of grade No result yet Final Not scored yet Practice (Not counted) 5 / 10"), words);
  // The grade so far is never the big one
  assert.ok(html.includes("line-height:1.1;\">INC</strong>") && !words.includes("Percentage"));
  assert.ok(text.includes("Final grade: INC\nStatus: Incomplete\nGrade so far: 1.50 (86.00%)\nMissing: Final\n"));
});

test("without any score", () => {
  const { html } = emailFor({ ...isIncomplete, percentage: null, grade_so_far: null, "Rizal'S Quiz": null, Practice: null, missing: ["Final", "Rizal'S Quiz"], category_results: { 1: null, 2: null } });
  assert.ok(wordsOf(html).includes("Grade so far: Nothing is scored yet Missing: Rizal&#39;S Quiz, Final "));
  assert.ok(!html.includes("null") && !html.includes("undefined"));
});

test("a long list of missing work is short at the top, and complete in the table", () => {
  const many = Array.from({ length: 12 }, (_, index) => ({ ...quiz, title: `Quiz ${index + 10}` }));
  const scores = Object.fromEntries(many.map(({ title }) => [title, null]));
  const words = wordsOf(emailFor({ ...isIncomplete, ...scores }, { assessments: [...many, final] }).html);
  assert.ok(words.includes("Missing: Quiz 10, Quiz 11, Quiz 12, Quiz 13, Quiz 14, and 8 more"), words);
  assert.equal(words.split("Not scored yet").length - 1, 13);
});

test("a category without counted work", () => {
  const { html } = emailFor({ ...isIncomplete, missing: [], waiting: ["Final exam"] }, { assessments: [quiz] });
  assert.ok(wordsOf(html).includes("Missing: any counted work in Final exam"));
  assert.ok(wordsOf(html).includes("Final exam 75% of grade No result yet No assessments yet"));
});

test("has attendance only if it counts", () => {
  assert.ok(!/attendance/i.test(emailFor().html));
  const categories = [...DETAILS.categories, { id: 3, name: "Class attendance", weight: 0.1, counting: "points", is_attendance: true }];
  for (const [attendance, text] of [[{ percentage: "87.50", is_marked: true }, "87.50%"], [{ percentage: null, is_marked: true }, "Excused"], [{ percentage: null, is_marked: false }, "Not marked"]]) {
    const { html } = emailFor({ attendance, category_results: { ...ana.category_results, 3: attendance.percentage } }, { categories });
    assert.ok(wordsOf(html).includes(`Class attendance 10% of grade ${text} Grading scale`), text);
  }
  const { text } = emailFor({ ...isIncomplete, waiting: ["Class attendance"], attendance: { percentage: null, is_marked: false }, category_results: { 1: "86.00", 2: null, 3: null } }, { categories });
  assert.ok(text.includes("Missing: Final, attendance\n"));
});

test("leaves room for the logo of the school, above the name of the class", () => {
  const { html } = emailFor();
  assert.equal(html.split("<!--school-logo-->").length, 2);
  assert.ok(html.indexOf("<!--school-logo-->") < html.indexOf("<h1"));
});
