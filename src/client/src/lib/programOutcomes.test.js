import assert from "node:assert/strict";
import { test } from "node:test";

import { blockedReason, linkedPrograms, listOutcomes, moved, unlinkedOutcomes, usedBy, withLink } from "./programOutcomes.js";

const programs = [
  { code: "BSCS", outcomes: [{ id: 1, code: "PO1", linked: [1, 2] }, { id: 2, code: "PO2", linked: [1] }] },
  { code: "BSIT", outcomes: [{ id: 3, code: "PO1", linked: [2] }] },
];

test("finds learning outcomes without any link", () => {
  const learning_outcomes = [{ code: 1 }, { code: 2 }, { code: 3 }];
  assert.deepEqual(unlinkedOutcomes({ learning_outcomes, programs }), [3]);
  assert.deepEqual(unlinkedOutcomes({ learning_outcomes, programs: [] }), [1, 2, 3]);
});

test("lists the program outcomes of a learning outcome", () => {
  assert.deepEqual(linkedPrograms(programs, 1), ["BSCS PO1, PO2"]);
  assert.deepEqual(linkedPrograms(programs, 2), ["BSCS PO1", "BSIT PO1"]);
  assert.deepEqual(linkedPrograms(programs, 3), []);
});

test("writes a list of learning outcomes", () => {
  assert.equal(listOutcomes([4]), "LO4");
  assert.equal(listOutcomes([1, 2, 4]), "LO1, LO2 and LO4");
});

test("adds and removes one link without changing the original", () => {
  assert.deepEqual(withLink(programs, 3, 1, true)[1].outcomes[0].linked, [1, 2]);
  assert.deepEqual(withLink(programs, 1, 1, false)[0].outcomes[0].linked, [2]);
  assert.deepEqual(withLink(programs, 1, 1, true)[0].outcomes[0].linked, [1, 2]);
  assert.deepEqual(programs[1].outcomes[0].linked, [2]);
});

test("explains why an outcome has to stay", () => {
  const [used, unused, old] = [
    { code: "PO1", is_active: true, link_count: 2 }, { code: "PO2", is_active: true, link_count: 0 }, { code: "PO3", is_active: false, link_count: 0 },
  ];
  const program = { code: "BSCS", outcomes: [used, unused, old] };
  assert.match(blockedReason("delete", used, program), /linked to 2 learning outcomes/);
  assert.equal(blockedReason("deactivate", used, program), null);
  assert.equal(blockedReason("delete", unused, program), null);
  const last = { code: "BSCS", outcomes: [used, old] };
  assert.match(blockedReason("deactivate", used, last), /last active outcome of BSCS/);
  assert.match(blockedReason("delete", used, last), /last active outcome of BSCS/);
  assert.equal(blockedReason("delete", old, last), null);
  assert.equal(blockedReason("activate", old, last), null);
});

test("a link in a deleted class keeps the outcome too", () => {
  const outcome = { code: "PO1", is_active: true, link_count: 0, deleted_link_count: 1 };
  const program = { code: "BSCS", outcomes: [outcome, { code: "PO2", is_active: true }] };
  assert.match(blockedReason("delete", outcome, program), /linked in a deleted class/);
  assert.equal(blockedReason("deactivate", outcome, program), null);
});

test("GE can be without outcomes, and defaults of courses keep an outcome", () => {
  const outcome = { code: "GEO1", is_active: true, link_count: 0, deleted_link_count: 0, course_link_count: 0 };
  assert.equal(blockedReason("delete", outcome, { id: null, code: "GE", outcomes: [outcome] }), null);
  const used = { ...outcome, course_link_count: 1 };
  assert.match(blockedReason("delete", used, { id: null, code: "GE", outcomes: [used] }), /default learning outcomes/);
  assert.equal(usedBy(outcome), "Not linked yet");
  assert.equal(usedBy({ link_count: 2, course_link_count: 1 }), "Linked to 2 learning outcomes in classes and 1 default outcome of courses");
});

test("moves an outcome up or down", () => {
  const outcomes = [{ id: 5 }, { id: 9 }, { id: 2 }];
  assert.deepEqual(moved(outcomes, 9, -1), [9, 5, 2]);
  assert.deepEqual(moved(outcomes, 9, 1), [5, 2, 9]);
});
