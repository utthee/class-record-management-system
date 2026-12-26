import assert from "node:assert/strict";
import { test } from "node:test";

import { isSchoolEmail } from "./schoolEmail.js";

test("only accepts the school domain", () => {
  for (const email of ["ana@g.msuiit.edu.ph", " Ana@G.MSUIIT.edu.ph "]) assert.ok(isSchoolEmail(email), email);
  for (const email of ["", "ana@gmail.com", "ana@gxmsuiit.edu.ph", "ana@g.msuiit.edu.ph.evil.com", "@g.msuiit.edu.ph", "a b@g.msuiit.edu.ph"]) {
    assert.ok(!isSchoolEmail(email), email);
  }
});
