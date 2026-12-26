import assert from "node:assert/strict";
import { test } from "node:test";

import { withCovers } from "./covers.js";

const item = (subject_code, academic_year = "2026-2027") => ({ subject_code, academic_year });

test("eight subjects get eight different colors", () => {
  const classes = withCovers(["A", "B", "C", "D", "E", "F", "G", "H"].map((code) => item(code)));
  assert.equal(new Set(classes.map(({ cover }) => cover.base)).size, 8);
});

test("sections of one subject match, and a new class does not change older ones", () => {
  const before = withCovers([item("CS101", "2025-2026"), item("CS101", "2025-2026"), item("CS102", "2025-2026")]);
  assert.equal(before[0].cover, before[1].cover);
  const after = withCovers([item("AA1"), item("CS101", "2025-2026"), item("CS101", "2025-2026"), item("CS102", "2025-2026")]);
  assert.deepEqual(after.slice(1), before);
});
