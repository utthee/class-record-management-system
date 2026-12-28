import assert from "node:assert/strict";
import { test } from "node:test";

import { LinkBook } from "./linkBook.js";

const LO1 = { id: 11, code: 1 };
const LO2 = { id: 12, code: 2 };
const PO1 = { id: 1, code: "PO1" };
const PO2 = { id: 2, code: "PO2" };
const PROGRAMS = [{ id: 5, code: "BSCS", outcomes: [{ ...PO1, linked: [1] }, { ...PO2, linked: [] }] }];
const rest = () => new Promise((resolve) => setTimeout(resolve));

/** A book with requests that the test answers by itself. */
function open() {
  const sent = [];
  const errors = [];
  const book = new LinkBook({
    programs: PROGRAMS,
    save: (learningOutcome, outcome, isLinked) => new Promise((resolve, reject) => {
      sent.push({ box: `LO${learningOutcome.code} ${outcome.code}`, isLinked, resolve, fail: () => reject(new Error("No connection")) });
    }),
    onError: ({ message }) => errors.push(message),
  });
  const linked = () => book.getPrograms()[0].outcomes.map((outcome) => outcome.linked);
  const state = () => { const { saving, failed } = book.getSummary(); return [saving, failed]; };
  return { book, sent, errors, linked, state };
}

test("a tick is on the screen right away, and then saved", async () => {
  const { book, sent, linked, state } = open();
  book.setLink(PO2, LO1, true);
  assert.deepEqual([linked(), state()], [[[1], [1]], [1, 0]]);
  sent[0].resolve();
  await rest();
  assert.deepEqual([linked(), state(), book.getUnsaved()], [[[1], [1]], [0, 0], []]);
});

test("quick changes of one box are sent one after another, and the last one wins", async () => {
  const { book, sent, linked, state } = open();
  for (const isLinked of [true, false, true, false]) book.setLink(PO2, LO1, isLinked);
  assert.equal(sent.length, 1);
  sent[0].resolve();
  await rest();
  assert.deepEqual(sent.map(({ isLinked }) => isLinked), [true, false]);
  sent[1].resolve();
  await rest();
  assert.deepEqual([linked(), state()], [[[1], []], [0, 0]]);
});

test("a failed tick stays on the screen, and Retry sends only what failed", async () => {
  const { book, sent, errors, linked, state } = open();
  book.setLink(PO2, LO1, true);
  book.setLink(PO2, LO2, true);
  sent[0].fail();
  sent[1].resolve();
  await rest();
  assert.deepEqual([linked(), state(), errors], [[[1], [1, 2]], [0, 1], ["No connection"]]);
  assert.deepEqual(book.getUnsaved(), [{ studentId: 1, title: "PO2", status: "failed", message: "No connection" }]);
  book.retryAll();
  assert.deepEqual([state(), sent.length, sent[2].box], [[1, 0], 3, "LO1 PO2"]);
  sent[2].resolve();
  await rest();
  assert.deepEqual([linked(), state()], [[[1], [1, 2]], [0, 0]]);
});

test("changing a failed tick back is sent too, because Flask may have stored it", async () => {
  const { book, sent, linked, state } = open();
  book.setLink(PO1, LO1, false);
  sent[0].fail();
  await rest();
  book.setLink(PO1, LO1, true);
  assert.equal(sent[1].isLinked, true);
  sent[1].resolve();
  await rest();
  assert.deepEqual([linked(), state()], [[[1], []], [0, 0]]);
});
