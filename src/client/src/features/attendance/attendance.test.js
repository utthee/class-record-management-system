import assert from "node:assert/strict";
import { test } from "node:test";

import { forAllPresent, isBefore, sessionName, settingErrors, toForm, today, toSettings, totalWith, warningText } from "./attendance.js";

const saved = { settings: { late_percent: 50, absence_limit: null }, category: null, total_weight: 1 };
const counted = { settings: { late_percent: 33.33, absence_limit: 5 }, category: { weight: 0.125 }, total_weight: 1 };

test("a class day has its date and label", () => {
  assert.equal(sessionName({ held_on: "2026-10-01", label: "Lab" }), "Thu, Oct 1, 2026, Lab");
  assert.equal(sessionName({ held_on: "2026-10-01", label: "" }), "Thu, Oct 1, 2026");
  assert.equal(today(new Date(2026, 0, 5, 23, 59)), "2026-01-05"); // the day on this computer, not in UTC
});

test("Mark all present keeps exceptions and skips who joined later", () => {
  const students = [{ id: 1, joined_on: null }, { id: 2, joined_on: "2026-10-15" }, { id: 3, joined_on: null }, { id: 4, joined_on: "2026-10-01" }, { id: 5, joined_on: "2026-10-15" }];
  const marks = { 3: "absent", 5: "present" };
  const { marked, skipped } = forAllPresent({ held_on: "2026-10-01" }, students, ({ id }) => marks[id]);
  assert.deepEqual([marked.map(({ id }) => id), skipped.map(({ id }) => id)], [[1, 4], [2]]);
  assert.equal(isBefore({ held_on: "2026-10-15" }, students[1]), false); // the day they joined counts
  // Without a joining date, a class day from long ago has everybody too
  assert.equal(forAllPresent({ held_on: "2020-01-01" }, [students[0], students[2]], () => null).marked.length, 2);
});

test("a warning names the absences and the limit", () => {
  assert.equal(warningText({ absent: 1, warning: "near" }, 2), "1 absence, near the limit of 2");
  assert.equal(warningText({ absent: 4, warning: "over" }, 3), "4 absences, over the limit of 3");
  assert.equal(warningText({ absent: 1, warning: null }, 9), null);
});

test("only changed settings are sent", () => {
  assert.deepEqual(toSettings(toForm(saved), saved), {});
  assert.deepEqual(toSettings(toForm(counted), counted), {});
  assert.deepEqual(toSettings({ ...toForm(saved), late: "75", limit: "3" }, saved), { late_percent: 75, absence_limit: 3 });
  assert.deepEqual(toSettings({ ...toForm(saved), isCounted: true, weight: "7.5" }, saved), { weight: 0.075, keep_total: true });
  assert.deepEqual(toSettings({ ...toForm(counted), isCounted: false, limit: "", keepTotal: false }, counted), { absence_limit: null, weight: null, keep_total: false });
  // The weight is not sent while attendance does not count
  assert.deepEqual(toSettings({ ...toForm(saved), weight: "20" }, saved), {});
});

test("wrong settings have a message", () => {
  const errors = (change) => Object.entries(settingErrors({ ...toForm(counted), ...change })).filter(([, message]) => message).map(([field]) => field);
  assert.deepEqual(errors({}), []);
  for (const late of ["", "101", "-1", "ten", "5.123"]) assert.deepEqual(errors({ late }), ["late"]);
  for (const limit of ["0", "2.5", "366", "x"]) assert.deepEqual(errors({ limit }), ["limit"]);
  for (const weight of ["", "0", "100.5"]) assert.deepEqual(errors({ weight }), ["weight"]);
  assert.deepEqual(errors({ weight: "", isCounted: false }), []);
});

test("the total with attendance", () => {
  assert.equal(totalWith({ isCounted: true, weight: "10" }, saved), 110);
  assert.equal(totalWith({ isCounted: true, weight: "20" }, counted), 107.5);
  assert.equal(totalWith({ isCounted: false, weight: "20" }, counted), 87.5);
});
