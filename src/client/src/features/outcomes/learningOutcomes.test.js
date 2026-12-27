import assert from "node:assert/strict";
import { test } from "node:test";

import { describeOutcomes, showPercent, studentResult, targetError } from "./learningOutcomes.js";

const student = (results, student_number = "1") => ({
  student_number,
  clo_info: Object.entries(results).map(([code, average_normalized]) => ({ learning_outcome_code: Number(code), average_normalized })),
});
const outcome = (code, target = 60) => ({ code, description: `Outcome ${code}`, target, is_own: target !== 60 });
const summary = (data, learning_outcomes, high_scores = []) => describeOutcomes({ data, learning_outcomes, high_scores });
test("the result of the class comes from Flask, and is kept as it is", () => {
  const result = { students: 2, reached: 1, attainment: "50.00", average: "61.25" };
  const list = summary([student({ 1: null }), student({ 1: 80 })], [{ ...outcome(1), result }, { ...outcome(2), result: null }]);
  assert.deepEqual(list.map((item) => item.result), [result, null]);
  assert.deepEqual(list.map(({ hasAssessment }) => hasAssessment), [true, false]);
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
