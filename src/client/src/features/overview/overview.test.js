import assert from "node:assert/strict";
import { test } from "node:test";

import { findAttention, gradeBars, includedText, isStarted, setupSteps, whyIncomplete } from "./overview.js";
import { inShort } from "../../lib/count.js";

const CLASS = { id: 7 };
const QUIET = {
  students: 30, assessments: 4, has_scores: true, upcoming: 0, waiting: [],
  categories: [{ name: "Quizzes", weight: 0.4 }, { name: "Exams", weight: 0.6 }],
  results: { passing: 28, failing: 2, incomplete: 0 },
  learning_outcomes: [{ code: 1, assessments: 2 }],
  attention: { missing: [], absences: { limit: 4, over: 0, at: 0, near: 0 }, high_scores: [], old_zeros: 0 },
};
const change = (attention, more) => ({ ...QUIET, ...more, attention: { ...QUIET.attention, ...attention } });
const missing = (number) => Array.from({ length: number }, (_, index) => ({ id: index + 1, title: `Quiz ${index + 1}`, students: 1 }));

test("a class with nothing to fix has an empty list", () => {
  assert.deepEqual(findAttention(QUIET, CLASS), []);
});

test("everything to fix, the most serious first, with where to fix it", () => {
  const found = findAttention(change(
    {
      missing: [{ id: 3, title: "Q & A #2", students: 2 }, { id: 4, title: "Quiz 9", students: 30 }],
      absences: { limit: 4, over: 1, at: 0, near: 2 },
      high_scores: [{ enrollment_id: 12, title: "Quiz 1" }, { enrollment_id: 13, title: "Quiz 1" }, { enrollment_id: 13, title: "Exam" }], old_zeros: 1,
    },
    { categories: [{ name: "Quizzes", weight: 0.9 }], learning_outcomes: [{ code: 1, assessments: 0 }, { code: 2, assessments: 1 }, { code: 3, assessments: 0 }] },
  ), CLASS);
  assert.deepEqual(found.map(({ title, text, to }) => [title, text, to]), [
    ["Weights add up to 90%, not 100%", "Final percentages are too low until this is fixed.", "/classes/7/categories"],
    ["3 scores are above the highest score", "In Quiz 1 and Exam.", "/classes/7/grades?student=12&assessment=Quiz+1"],
    ["1 old zero to review", "It may be a missing score, and counts as 0 for now.", "/classes/7/grades?review=zeros"],
    ["Q & A #2", "2 scores missing", "/classes/7/grades?assessment=Q+%26+A+%232"],
    ["Quiz 9", "Nobody has a score yet", "/classes/7/grades?assessment=Quiz+9"],
    ["3 students near, at or over the absence limit", "The limit is 4: 1 over it and 2 near it.", "/classes/7/attendance?view=results"],
    ["LO1 and LO3 have no assessment that counts", "Choose it in an assessment to see its result.", "/classes/7/classwork"],
  ]);
});

test("says that INC students are in the numbers so far", () => {
  const text = (passing, failing, incomplete, students = 30) => includedText({ students, results: { passing, failing, incomplete } });
  assert.equal(text(28, 2, 0), null);
  assert.equal(text(28, 2, 2), "included in the numbers so far");
  assert.equal(text(0, 30, 30), "included in the numbers so far");
  assert.equal(text(20, 5, 8), "3 included in the numbers so far"); // 5 of them have no score at all
  assert.equal(text(20, 5, 5), null);
});

test("a new class has steps instead of a list of what is missing", () => {
  const fresh = change({ missing: missing(4) }, { students: 0, has_scores: false, learning_outcomes: [{ code: 1, assessments: 0 }] });
  assert.ok(!isStarted(fresh));
  assert.deepEqual(findAttention(fresh, CLASS), []);
  const done = (more) => setupSteps({ ...QUIET, ...more }, CLASS).map(({ isDone }) => isDone);
  assert.deepEqual(done({ students: 0, assessments: 0, has_scores: false }), [false, false, false, false]);
  assert.deepEqual(done({ has_scores: false }), [true, true, true, false]);
  assert.deepEqual(done({ has_scores: false, categories: [{ weight: 0.5 }] }), [true, false, true, false]);
});

test("says why students are INC", () => {
  assert.equal(whyIncomplete(QUIET), null);
  // The label of INC and Needs attention say this already
  assert.equal(whyIncomplete(change({ missing: missing(1) }, { results: { passing: 28, failing: 2, incomplete: 2 } })), null);
  // Without a grade so far, the label does not
  assert.equal(whyIncomplete(change({ missing: missing(1) }, { results: { passing: 0, failing: 0, incomplete: 30 } })), "30 students are INC, because scores are missing.");
  assert.equal(whyIncomplete(change({}, { results: { passing: 28, failing: 2, incomplete: 30 }, upcoming: 2 })), "30 students are INC, because 2 assessments are still ahead.");
  const categories = [...QUIET.categories, { name: "Attendance", weight: 0, is_attendance: true }];
  assert.equal(
    whyIncomplete(change({ missing: missing(1) }, { categories, results: { incomplete: 30 }, upcoming: 1, waiting: ["Attendance", "Exams"] })),
    "30 students are INC, because scores are missing, 1 assessment is still ahead, Exams has no work that counts yet and some attendance is not marked.",
  );
});

test("shows the grades so far only while nobody has a final grade", () => {
  const grades = [{ final_grade: 1, students: 0, so_far: 4 }, { final_grade: 1.25, students: 0, so_far: 2 }];
  assert.deepEqual(gradeBars({ grades, results: { incomplete: 6 } }), { isSoFar: true, bars: [{ grade: "1.00", students: 4 }, { grade: "1.25", students: 2 }], most: 4 });
  grades[1].students = 1;
  assert.deepEqual(gradeBars({ grades, results: { incomplete: 6 } }), { isSoFar: false, bars: [{ grade: "1.00", students: 0 }, { grade: "1.25", students: 1 }], most: 6 });
});

test("lists of names", () => {
  assert.deepEqual([["A"], ["A", "B"], ["A", "B", "C"], ["A", "B", "C", "D"]].map((names) => inShort(names)), ["A", "A and B", "A, B and C", "A, B, C and 1 more"]);
});
