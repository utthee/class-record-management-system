import assert from "node:assert/strict";
import { test } from "node:test";

import { parseScore } from "./parseScore.js";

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
