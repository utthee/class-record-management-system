import assert from "node:assert/strict";
import { test } from "node:test";

import { computeRow, parseScore } from "./grades.js";

const NORMAL = { Quiz: { max_score: 50, weight: 0.4 }, Final: { max_score: 100, weight: 0.6 } };
const UNDER = { Quiz: { max_score: 50, weight: 0.4 }, Final: { max_score: 100, weight: 0.4 } };
const OVER = { Quiz: { max_score: 50, weight: 0.7 }, Final: { max_score: 100, weight: 0.6 } };

// Recorded from the original code before the redesign
const BASELINE = [
  ["normal scores", { Quiz: 43, Final: 77.5 }, NORMAL, "80.90", "1.75"],
  ["zeros", { Quiz: 0, Final: 0 }, NORMAL, "0.00", "5.00"],
  ["blank as null", { Quiz: null, Final: 80 }, NORMAL, "48.00", "5.00"],
  ["blank as empty text", { Quiz: "", Final: 80 }, NORMAL, "48.00", "5.00"],
  ["maximum scores", { Quiz: 50, Final: 100 }, NORMAL, "100.00", "1.00"],
  ["weights total 80%", { Quiz: 50, Final: 100 }, UNDER, "80.00", "1.75"],
  ["weights total 130%", { Quiz: 50, Final: 100 }, OVER, "130.00", "1.00"],
  ["above the maximum", { Quiz: 60, Final: 100 }, NORMAL, "108.00", "1.00"],
  ["negative", { Quiz: -5, Final: 50 }, NORMAL, "26.00", "5.00"],
  ["exactly 50", { Quiz: 25, Final: 50 }, NORMAL, "50.00", "3.00"],
  ["49.996 displays as 50.00", { Quiz: 25, Final: 49.9934 }, NORMAL, "50.00", "5.00"],
];

for (const [name, row, assessments, percentage, gwa] of BASELINE) {
  test(`computeRow: ${name}`, () => {
    assert.deepEqual(computeRow(row, assessments), { ...row, percentage, gwa });
  });
}

test("parseScore accepts numbers up to the maximum and blanks", () => {
  assert.deepEqual(parseScore(" 43.5 ", 50), { value: 43.5 });
  assert.deepEqual(parseScore("50", 50), { value: 50 });
  assert.deepEqual(parseScore("0", 50), { value: 0 });
  assert.deepEqual(parseScore("", 50), { value: null });
});

test("parseScore flags invalid scores instead of changing them", () => {
  assert.equal(parseScore("51", 50).error, "Highest score is 50");
  assert.equal(parseScore("-5", 50).error, "Scores can't be negative");
  for (const text of ["abc", "4 5", "1,5", "1e3", "."]) assert.equal(parseScore(text, 50).error, "Enter a number", text);
});
