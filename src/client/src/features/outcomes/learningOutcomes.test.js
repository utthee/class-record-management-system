import assert from "node:assert/strict";
import { test } from "node:test";

import { showPercent, studentResult, summarizeOutcomes, targetError } from "./learningOutcomes.js";

const student = (results, student_number = "1") => ({
  student_number,
  total_students: 4,
  clo_info: Object.entries(results).map(([code, average_normalized]) => ({ learning_outcome_code: Number(code), average_normalized })),
});
const outcome = (code, target = 60) => ({ code, description: `Outcome ${code}`, target, is_own: target !== 60 });
const summary = (data, learning_outcomes, high_scores = []) => summarizeOutcomes({ data, learning_outcomes, high_scores });
const numbers = (list) => list.map(({ average, reached, attainment }) => ({ average, reached, attainment }));

test("every outcome is compared with its own target", () => {
  const students = [student({ 1: 80, 2: 80 }), student({ 1: 60, 2: 74.99 }), student({ 1: 40, 2: 75 })];
  assert.deepEqual(numbers(summary(students, [outcome(1), outcome(2, 75)])), [
    { average: 60, reached: 2, attainment: 50 },
    { average: (80 + 74.99 + 75) / 3, reached: 2, attainment: 50 },
  ]);
});

test("without results there is not enough data, which is not 0%", () => {
  const list = summary([student({ 1: null }), student({ 1: null })], [outcome(1), outcome(2)]);
  assert.deepEqual(numbers(list), [{ average: null, reached: 0, attainment: null }, { average: null, reached: 0, attainment: null }]);
  assert.deepEqual(list.map(({ hasAssessment }) => hasAssessment), [true, false]);
  assert.deepEqual(summary([], [outcome(1)])[0].attainment, null);
  assert.equal(summary([student({ 1: 0 })], [outcome(1)])[0].attainment, 0);
});

test("scores above the highest score mark the outcome and the student", () => {
  const high = [{ student_number: "7", title: "Quiz", score: 20, max_score: 10, learning_outcomes: [2] }];
  const alice = student({ 1: 50, 2: 95 }, "7"); // under 100% on average, but still wrong
  assert.deepEqual(summary([alice], [outcome(1), outcome(2)], high).map(({ isAffected }) => isAffected), [false, true]);
  assert.deepEqual(studentResult(alice, outcome(2), high), { result: 95, isBelow: false, isAffected: true });
  assert.deepEqual(studentResult(alice, outcome(1), high), { result: 50, isBelow: true, isAffected: false });
  assert.equal(studentResult(student({ 2: 95 }, "8"), outcome(2), high).isAffected, false);
});

test("the target itself is enough, and no result is not below it", () => {
  assert.equal(studentResult(student({ 1: 60 }), outcome(1), []).isBelow, false);
  assert.deepEqual(studentResult(student({ 1: null }), outcome(1), []), { result: null, isBelow: false, isAffected: false });
});

test("targets are whole numbers from 1 to 100", () => {
  for (const text of ["1", "60", " 100 "]) assert.equal(targetError(text), undefined);
  for (const text of ["", "0", "101", "-5", "60.5", "sixty", "1e2"]) assert.ok(targetError(text), text);
});

test("percentages have no needless zeros", () => {
  assert.deepEqual([32, "92.31", "60.00", 66.666, 0, 200].map(showPercent), ["32%", "92.31%", "60%", "66.67%", "0%", "200%"]);
});
