import assert from "node:assert/strict";
import { test } from "node:test";

import { nextOutcomeCode } from "./outcomeCodes.js";

test("continues the codes of the outcomes", () => {
  assert.equal(nextOutcomeCode([]), "PO1");
  assert.equal(nextOutcomeCode(["PO1"]), "PO2");
  assert.equal(nextOutcomeCode(["PO9"]), "PO10");
  assert.equal(nextOutcomeCode(["SO-01", "SO-02"]), "SO-03");
  assert.equal(nextOutcomeCode(["PO1", " po2 "]), "po3");
});

test("never suggests a code that is used", () => {
  assert.equal(nextOutcomeCode(["PO3", "PO2"]), "PO4");
  assert.equal(nextOutcomeCode(["po3", "PO2"]), "PO4");
  assert.equal(nextOutcomeCode(["PO1", "PO3"]), "PO4");
});

test("works without a number, and leaves out codes that are too long", () => {
  assert.equal(nextOutcomeCode(["Ethics"]), "PO1");
  assert.equal(nextOutcomeCode(["PO1", ""]), "PO2");
  assert.equal(nextOutcomeCode(["LONGCODE99"]), "");
});
