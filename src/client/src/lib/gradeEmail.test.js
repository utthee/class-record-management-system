import assert from "node:assert/strict";
import { test } from "node:test";

import { gradeEmail } from "./gradeEmail.js";

const DETAILS = {
  student: { first_name: "Ana <b>", last_name: "Cruz", email: "ana@example.com", percentage: "80.90", final_grade: "1.75", "Rizal'S Quiz": 43, missing: [] },
  assessments: [{ title: "Rizal'S Quiz", weight: 0.07, max_score: 50 }],
  section: { subject_code: "CS101", section_code: "CS3", academic_year: "2026-2027", semester: "1st Semester" },
  subjectName: "Programming & Design",
  teacher: "Sample Teacher",
};
const email = gradeEmail(DETAILS);

test("keeps the recipient, subject and text format", () => {
  assert.equal(email.to, "ana@example.com");
  assert.equal(email.subject, "Grades for CS101 - CS3");
  assert.equal(email.text, "Grades for Ana <b> Cruz: 80.90% (Final grade: 1.75)");
});

test("shows the scores and escapes names", () => {
  for (const text of ["Ana &lt;b&gt; Cruz", "Rizal&#39;S Quiz", "7% of grade", "43 out of 50", "80.90%", "Good Standing", "Programming &amp; Design"]) {
    assert.ok(email.html.includes(text), text);
  }
  assert.ok(!email.html.includes("<b>") && !email.html.includes("Incomplete"));
});

test("marks a grade with missing scores as incomplete", () => {
  const assessments = [...DETAILS.assessments, { title: "Final", weight: 0.93, max_score: 100 }];
  const partial = gradeEmail({ ...DETAILS, assessments, student: { ...DETAILS.student, Final: null, missing: ["Final"] } });
  for (const text of ["Incomplete", "Not scored yet", "80.90%"]) assert.ok(partial.html.includes(text), text);
  assert.ok(!partial.html.includes("Good Standing") && !partial.html.includes("null"));
  assert.match(partial.text, /80.90% \(Final grade: 1.75\) - Incomplete$/);

  const none = gradeEmail({
    ...DETAILS,
    assessments,
    student: { ...DETAILS.student, "Rizal'S Quiz": null, Final: null, percentage: null, final_grade: null, missing: ["Rizal'S Quiz", "Final"] },
  });
  assert.ok(none.html.includes("No grade yet") && !none.html.includes("null"));
  assert.match(none.text, /No grade yet - Incomplete$/);
});
