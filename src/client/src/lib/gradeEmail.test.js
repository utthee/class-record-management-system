import assert from "node:assert/strict";
import { test } from "node:test";

import { gradeEmail } from "./gradeEmail.js";

const email = gradeEmail({
  student: { first_name: "Ana <b>", last_name: "Cruz", email: "ana@example.com", percentage: "80.90", gwa: "1.75", "Rizal'S Quiz": 43 },
  assessments: [{ title: "Rizal'S Quiz", weight: 0.07, max_score: 50 }],
  section: { subject_code: "CS101", section_code: "CS3", academic_year: "2026-2027", semester: "1st Semester" },
  subjectName: "Programming & Design",
  teacher: "Sample Teacher",
});

test("keeps the recipient, subject and text format", () => {
  assert.equal(email.to, "ana@example.com");
  assert.equal(email.subject, "Grades for CS101 - CS3");
  assert.equal(email.text, "Grades for Ana <b> Cruz: 80.90% (GWA: 1.75)");
});

test("shows the scores and escapes names", () => {
  for (const text of ["Ana &lt;b&gt; Cruz", "Rizal&#39;S Quiz", "7% of grade", "43 out of 50", "80.90%", "Good Standing", "Programming &amp; Design"]) {
    assert.ok(email.html.includes(text), text);
  }
  assert.ok(!email.html.includes("<b>"));
});
