import assert from "node:assert/strict";
import { test } from "node:test";

import { summarizeOutcomes } from "./outcomes.js";

const student = (results, total_students = 4) => ({
  total_students,
  clo_info: Object.entries(results).map(([code, average_normalized]) => ({ learning_outcome_code: Number(code), average_normalized })),
});

test("counts averages, students who reached the target, and attainment", () => {
  const students = [student({ 1: 80, 10: 50 }), student({ 1: 60 }), student({ 2: 90, 1: 40 })];
  assert.deepEqual(summarizeOutcomes(students, 60), [
    { code: 1, average: 60, reached: 2, attainment: 50 },
    { code: 2, average: 90, reached: 1, attainment: 25 },
    { code: 10, average: 50, reached: 0, attainment: 0 },
  ]);
});

test("a class without results has no outcomes", () => {
  assert.deepEqual(summarizeOutcomes([], 60), []);
});

test("students without any scored work have no result", () => {
  const students = [student({ 1: 80, 2: null }), student({ 1: null, 2: null })];
  assert.deepEqual(summarizeOutcomes(students, 60), [
    { code: 1, average: 80, reached: 1, attainment: 25 },
    { code: 2, average: null, reached: 0, attainment: 0 },
  ]);
});
