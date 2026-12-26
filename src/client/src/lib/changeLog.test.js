import assert from "node:assert/strict";
import { test } from "node:test";

import { describeEntry } from "./changeLog.js";

test("describes an admin action with old and new values", () => {
  const entry = {
    action: "change_details", target: "tess@example.com", changed_by: "ada@example.com", computer_user: null,
    changes: { faculty_id: [null, "F-1"], department: ["CS", ""] },
  };
  assert.deepEqual(describeEntry(entry), {
    title: "Changed the details of",
    target: "tess@example.com",
    who: "ada@example.com",
    changes: [{ field: "Faculty ID", from: "empty", to: "F-1" }, { field: "Department", from: "CS", to: "empty" }],
  });
});

test("says when a command was used, and shows unknown names as they are", () => {
  const entry = { action: "new_action", target: "x", changed_by: "Yusuf", computer_user: "LEGION", changes: { year_level: [1, 2] } };
  const { title, who, changes } = describeEntry(entry);
  assert.equal(title, "new_action");
  assert.equal(who, "Yusuf, with a command on the computer account LEGION");
  assert.deepEqual(changes, [{ field: "Year level", from: "1", to: "2" }]);
});

test("shows if an outcome is active", () => {
  const entry = { action: "set_outcome_active", target: "BSCS PO1", changed_by: "ada@example.com", computer_user: null, changes: { is_active: [true, false] } };
  assert.deepEqual(describeEntry(entry).changes, [{ field: "Status", from: "active", to: "not active" }]);
});
