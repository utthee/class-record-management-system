import assert from "node:assert/strict";
import { test } from "node:test";

import { passingFrom, PASSING_GRADES, rangesOf, scaleErrors, scaleInWords, toMinimums, toValues } from "./gradingScale.js";

const DEFAULT = [98, 92, 86, 80, 74, 68, 62, 56, 50];
const change = (grade, text) => ({ ...toValues(DEFAULT), [grade]: text });

test("shows the range of every grade without a gap", () => {
  assert.deepEqual(rangesOf(DEFAULT).map(({ grade, text }) => `${grade} ${text}`), [
    "1.00 98 and up", "1.25 92 to 97.99", "1.50 86 to 91.99", "1.75 80 to 85.99", "2.00 74 to 79.99",
    "2.25 68 to 73.99", "2.50 62 to 67.99", "2.75 56 to 61.99", "3.00 50 to 55.99", "5.00 Below 50",
  ]);
  const narrow = rangesOf([100, 99.99, 80.5, 80.29, 70, 60, 50, 40, 0.07]);
  assert.deepEqual(narrow.slice(1, 5).map(({ text }) => text), ["99.99", "80.5 to 99.98", "80.29 to 80.49", "70 to 80.28"]);
  assert.equal(narrow.at(-1).text, "Below 0.07");
  assert.match(scaleInWords(DEFAULT), /^1.00: 98 and up; 1.25: 92 to 97.99;.*5.00: Below 50$/);
});

test("reads back what the form shows", () => {
  assert.deepEqual(toMinimums(toValues(DEFAULT)), DEFAULT);
  assert.deepEqual(toMinimums(change("1.25", " 92.50 "))[1], 92.5);
  assert.equal(Object.keys(toValues(DEFAULT)).join(), PASSING_GRADES.join());
});

test("says which percentage has to be fixed", () => {
  assert.deepEqual(scaleErrors(toValues(DEFAULT)), {});
  for (const text of ["", "x", "-1", "100.01", "1e1", "9 8"]) assert.deepEqual(scaleErrors(change("1.00", text)), { "1.00": "Enter a number from 0 to 100" }, text);
  assert.deepEqual(scaleErrors(change("1.50", "86.005")), { "1.50": "Use up to two decimals" });
  assert.deepEqual(scaleErrors(change("3.00", "0")), { "3.00": "Must be above 0, because 5.00 starts there" });
  assert.deepEqual(scaleErrors(change("1.25", "98")), { "1.25": "Must be lower than 98, where 1.00 starts" });
  assert.deepEqual(scaleErrors(change("1.25", "85")), { "1.50": "Must be lower than 85, where 1.25 starts" });
});

test("where passing starts, as it was set", () => {
  assert.deepEqual([[98, 50], [98, 49.5], [98, 60.25]].map(passingFrom), ["50%", "49.50%", "60.25%"]);
});
