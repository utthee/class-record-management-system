import assert from "node:assert/strict";
import { test } from "node:test";

import { readDraft, removeDraft, saveDraft } from "./drafts.js";

function fakeStorage() {
  const items = new Map();
  return { getItem: (key) => items.get(key) ?? null, setItem: (key, value) => items.set(key, value), removeItem: (key) => items.delete(key) };
}

test("gives the text back until it is removed", () => {
  const storage = fakeStorage();
  assert.equal(readDraft("a", { name: "" }, storage), null);
  saveDraft("a", { name: "" }, { name: "Typed" }, storage);
  assert.deepEqual(readDraft("a", { name: "" }, storage), { name: "Typed" });
  assert.equal(readDraft("b", { name: "" }, storage), null); // another form or account
  removeDraft("a", storage);
  assert.equal(readDraft("a", { name: "" }, storage), null);
});

test("an outdated draft is not used", () => {
  const storage = fakeStorage();
  saveDraft("a", { outcomes: ["One", "Two"] }, { outcomes: ["One", "Changed"] }, storage);
  assert.equal(readDraft("a", { outcomes: ["Two"] }, storage), null);
});

test("works without storage", () => {
  const blocked = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); }, removeItem: () => { throw new Error("blocked"); } };
  saveDraft("a", {}, {}, blocked);
  removeDraft("a", blocked);
  assert.equal(readDraft("a", {}, blocked), null);
});
