import assert from "node:assert/strict";
import { test } from "node:test";

import { gradeWarnings } from "./gradeWarnings.js";

const weights = (...list) => list.map((weight) => ({ weight }));

test("no warnings when everything is ready", () => {
  assert.deepEqual(gradeWarnings({ categories: weights(0.3, 0.7), incomplete: 0, oldZeros: 0 }), []);
});

test("warns about weights and incomplete grades", () => {
  assert.match(gradeWarnings({ categories: weights(0.3, 0.5), incomplete: 0, oldZeros: 0 })[0], /80%, not 100%, .* too low/);
  assert.match(gradeWarnings({ categories: weights(0.7, 0.6), incomplete: 0, oldZeros: 0 })[0], /130%, not 100%, .* too high/);
  assert.equal(gradeWarnings({ categories: weights(1), incomplete: 1, missing: 1, oldZeros: 0 })[0], "1 student will have INC as the final grade, because 1 score is missing. The result so far is beside it.");
  assert.equal(gradeWarnings({ categories: weights(1), incomplete: 2, missing: 5, oldZeros: 0, showsSoFar: false })[0], "2 students will have INC as the final grade, because 5 scores are missing.");
  assert.match(gradeWarnings({ categories: weights(1), incomplete: 2, missing: 0, isWaiting: true, oldZeros: 0 })[0], /because some counted work or attendance is not there yet\./);
  assert.match(gradeWarnings({ categories: weights(1), incomplete: 2, missing: 1, isWaiting: true, oldZeros: 0 })[0], /because 1 score is missing and some counted work or attendance is not there yet\./);
  assert.match(gradeWarnings({ categories: weights(1), incomplete: 0, oldZeros: 3 })[0], /^3 old zeros are not reviewed/);
});

test("warns about scores above the highest score", () => {
  assert.match(gradeWarnings({ categories: weights(1), incomplete: 0, oldZeros: 0, highScores: 1 })[0], /^1 score is above .* a grade may be wrong/);
  assert.match(gradeWarnings({ categories: weights(1), incomplete: 0, oldZeros: 0, highScores: 2 })[0], /^2 scores are above .* Correct them first/);
});
