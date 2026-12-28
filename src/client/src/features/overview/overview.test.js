import assert from "node:assert/strict";
import { test } from "node:test";

import { findAttention, gradeBars, inShort, isStarted, setupSteps, whyIncomplete } from "./overview.js";

const CLASS = { id: 7 };
const QUIET = {
  students: 30, assessments: 4, has_scores: true, upcoming: 0, waiting: [],
  categories: [{ name: "Quizzes", weight: 0.4 }, { name: "Exams", weight: 0.6 }],
  results: { passing: 28, failing: 2, incomplete: 0 },
  learning_outcomes: [{ code: 1, assessments: 2 }],
  attention: { missing: [], absences: { limit: 4, students: [] }, high_scores: [], old_zeros: 0 },
};
const change = (attention, more) => ({ ...QUIET, ...more, attention: { ...QUIET.attention, ...attention } });
const missing = (number) => Array.from({ length: number }, (_, index) => ({ id: index + 1, title: `Quiz ${index + 1}`, students: index === 0 ? 30 : 1 }));

test("a class with nothing to fix has an empty list", () => {
  assert.deepEqual(findAttention(QUIET, CLASS), []);
});

test("everything to fix, in this order, with where to fix it", () => {
  const found = findAttention(change(
    {
      missing: [{ id: 3, title: "Q & A #2", students: 2 }],
      absences: { limit: 4, students: [{ name: "Ana Cruz", absent: 5, warning: "over" }, { name: "Ben Uy", absent: 3, warning: "near" }, { name: "C", absent: 3, warning: "near" }] },
      high_scores: [{ enrollment_id: 12, name: "Ana Cruz", title: "Quiz 1", score: 27, max_score: 25 }], old_zeros: 1,
    },
    { categories: [{ name: "Quizzes", weight: 0.9 }], learning_outcomes: [{ code: 1, assessments: 0 }, { code: 2, assessments: 1 }, { code: 3, assessments: 0 }] },
  ), CLASS);
  assert.deepEqual(found.map(({ title, text, to }) => [title, text, to]), [
    ["Q & A #2", "2 scores missing", "/classes/7/grades?assessment=Q+%26+A+%232"],
    ["3 students near, at or over the absence limit", "Ana Cruz (5 absences, over the limit of 4), Ben Uy (3 absences, near the limit of 4) and 1 more", "/classes/7/attendance?view=results"],
    ["Weights add up to 90%, not 100%", "Final percentages are too low until this is fixed.", "/classes/7/categories"],
    ["1 score is above the highest score", "Ana Cruz, Quiz 1: 27 out of 25", "/classes/7/grades?student=12&assessment=Quiz+1"],
    ["1 old zero to review", "It may be a missing score, and counts as 0 for now.", "/classes/7/grades?review=zeros"],
    ["LO1 and LO3 have no assessment that counts", "Choose it in an assessment to see its result.", "/classes/7/classwork"],
  ]);
});

test("many missing scores never hide the rest", () => {
  const found = findAttention(change({ missing: missing(20), old_zeros: 2 }), CLASS);
  assert.equal(found.filter(({ isExtra }) => isExtra).length, 17);
  assert.equal(found[0].text, "Nobody has a score yet");
  assert.ok(!found.at(-1).isExtra && found.at(-1).key === "zeros");
  // Four fit without a button
  assert.equal(findAttention(change({ missing: missing(4) }), CLASS).filter(({ isExtra }) => isExtra).length, 0);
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
  const categories = [...QUIET.categories, { name: "Attendance", weight: 0, is_attendance: true }];
  assert.equal(
    whyIncomplete(change({ missing: missing(1) }, { categories, results: { incomplete: 30 }, upcoming: 1, waiting: ["Attendance", "Exams"] })),
    "30 students are INC, because scores are missing, 1 assessment is still ahead, Exams has no work that counts yet and some attendance is not marked. Their grades so far are in these numbers too.",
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
