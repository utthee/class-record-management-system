import assert from "node:assert/strict";
import { test } from "node:test";

import { gradeWarnings } from "./gradeWarnings.js";

const weights = (...list) => list.map((weight) => ({ weight }));

test("no warnings when everything is ready", () => {
  assert.deepEqual(gradeWarnings({ assessments: weights(0.3, 0.7), incomplete: 0, oldZeros: 0 }), []);
});

test("warns about weights and incomplete grades", () => {
  assert.match(gradeWarnings({ assessments: weights(0.3, 0.5), incomplete: 0, oldZeros: 0 })[0], /80%, not 100%, .* too low/);
  assert.match(gradeWarnings({ assessments: weights(0.7, 0.6), incomplete: 0, oldZeros: 0 })[0], /130%, not 100%, .* too high/);
  assert.match(gradeWarnings({ assessments: weights(1), incomplete: 1, oldZeros: 0 })[0], /^1 student has work/);
  assert.match(gradeWarnings({ assessments: weights(1), incomplete: 2, oldZeros: 0 })[0], /^2 students have work/);
  assert.match(gradeWarnings({ assessments: weights(1), incomplete: 0, oldZeros: 3 })[0], /^3 old zeros are not reviewed/);
});

test("warns about scores above the highest score", () => {
  assert.match(gradeWarnings({ assessments: weights(1), incomplete: 0, oldZeros: 0, highScores: 1 })[0], /^1 score is above .* a grade may be wrong/);
  assert.match(gradeWarnings({ assessments: weights(1), incomplete: 0, oldZeros: 0, highScores: 2 })[0], /^2 scores are above .* Correct them first/);
});
