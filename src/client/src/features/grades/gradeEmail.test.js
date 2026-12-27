import assert from "node:assert/strict";
import { test } from "node:test";

import { FULL_NAME } from "../../lib/app.js";
import { gradeEmail } from "./gradeEmail.js";

const DETAILS = {
  student: { first_name: "Ana <b>", last_name: "Cruz", email: "ana@example.com", percentage: "80.90", final_grade: "1.75", "Rizal'S Quiz": 43, is_incomplete: false },
  assessments: [{ title: "Rizal'S Quiz", date_given: "2026-10-01", category_id: 1, is_counted: true, share: 0.0712, max_score: 50 }],
  categories: [{ id: 1, name: "Quizzes & drills", weight: 0.25, counting: "points" }, { id: 2, name: "Final exam", weight: 0.75, counting: "points" }],
  classInfo: { course_code: "CS101", section_code: "CS3", academic_year: "2026-2027", semester: "1st Semester" },
  courseName: "Programming & Design",
  minimums: [97.5, 92, 86, 80, 74, 68, 62, 56, 50],
  teacher: "Sample Teacher",
};
const email = gradeEmail(DETAILS);

test("keeps the recipient, subject and text format", () => {
  assert.equal(email.to, "ana@example.com");
  assert.equal(email.subject, "Grades for CS101 - CS3");
  assert.equal(email.text, "Grades for Ana <b> Cruz: 80.90% (Final grade: 1.75)\nGrading scale: 1.00: 97.5 and up; 1.25: 92 to 97.49; 1.50: 86 to 91.99; 1.75: 80 to 85.99; 2.00: 74 to 79.99; 2.25: 68 to 73.99; 2.50: 62 to 67.99; 2.75: 56 to 61.99; 3.00: 50 to 55.99; 5.00: Below 50");
});

test("shows the scores and escapes names", () => {
  for (const text of ["Ana &lt;b&gt; Cruz", "Rizal&#39;S Quiz", "about 7% of grade", "Quizzes &amp; drills, 25% of grade", "Final exam, 75% of grade", "Nothing here yet", "43 out of 50", "80.90%", "Good Standing", "Final grade", "92 to 97.49", "Below 50", "Programming &amp; Design"]) {
    assert.ok(email.html.includes(text), text);
  }
  assert.ok(!email.html.includes("<b>") && !email.html.includes("Incomplete"));
});

test("marks a grade with missing scores as incomplete", () => {
  const assessments = [...DETAILS.assessments, { title: "Final", date_given: "2026-10-02", category_id: 2, is_counted: true, share: 0.75, max_score: 100 }, { title: "Practice", date_given: "2026-10-02", category_id: 2, is_counted: false, share: 0, max_score: 10 }];
  const partial = gradeEmail({ ...DETAILS, assessments, student: { ...DETAILS.student, Final: null, Practice: 5, final_grade: "INC", grade_so_far: "1.75", is_incomplete: true } });
  for (const text of ["Incomplete", "INC", "Grade so far", "1.75 so far", "Not scored yet", "80.90% so far", "Not counted in the grade", "5 out of 10"]) assert.ok(partial.html.includes(text), text);
  assert.ok(!partial.html.includes("Good Standing") && !partial.html.includes("null"));
  // 1.75 is never the final grade, not even without its label
  assert.ok(!/>1\.75</.test(partial.html.split("Scores</h2>")[0]) && !partial.html.includes(">80.90%<"));
  assert.ok(partial.text.startsWith("Grades for Ana <b> Cruz: Final grade: INC (incomplete). Grade so far: 1.75, percentage so far: 80.90%\n"));

  const none = gradeEmail({
    ...DETAILS,
    assessments,
    student: { ...DETAILS.student, "Rizal'S Quiz": null, Final: null, Practice: null, percentage: null, final_grade: "INC", grade_so_far: null, is_incomplete: true },
  });
  assert.ok(none.html.includes("INC") && !none.html.includes("null"));
  assert.match(none.text, /Final grade: INC \(incomplete\)\. Nothing is scored yet\n/);
});

test("shows the attendance rate if attendance counts", () => {
  const categories = [...DETAILS.categories, { id: 3, name: "Attendance", weight: 0.1, counting: "points", is_attendance: true }];
  for (const [attendance, text] of [[{ percentage: "87.50", is_marked: true }, "87.50%"], [{ percentage: null, is_marked: true }, "Excused"], [{ percentage: null, is_marked: false }, "Not marked"]]) {
    const { html } = gradeEmail({ ...DETAILS, categories, student: { ...DETAILS.student, attendance } });
    assert.ok(html.includes("Attendance rate") && html.includes(text), text);
  }
  assert.ok(!email.html.includes("Attendance"));
});

test("says which app it is from, and leaves room for the logo of the school", () => {
  assert.ok(email.html.includes(`Sent from ${FULL_NAME}.`));
  assert.equal(email.html.split("<!--school-logo-->").length, 2);
  assert.ok(email.html.indexOf("<!--school-logo-->") < email.html.indexOf("<h1"));
});
