import assert from "node:assert/strict";
import { test } from "node:test";

import { AttendanceBook } from "./attendanceBook.js";

/** A book with students 1 to 3, where every save waits until answer() or fail() is called. */
function setup() {
  const db = Object.fromEntries([1, 2, 3].map((id) => [id, { enrollment_id: id, marks: { 7: id === 3 ? "absent" : undefined }, notes: {}, saves: 0 }]));
  const requests = [];
  const book = new AttendanceBook({
    students: Object.values(db),
    nameOfSession: (id) => `Day ${id}`,
    save: (sessionId, marks) => new Promise((resolve, reject) => {
      requests.push({
        sessionId, marks,
        answer: async () => {
          resolve(marks.map(({ enrollment_id, status, note }) => {
            const old = db[enrollment_id];
            db[enrollment_id] = {
              ...old, saves: old.saves + 1,
              marks: status === undefined ? old.marks : { ...old.marks, [sessionId]: status ?? undefined },
              notes: note === undefined ? old.notes : { ...old.notes, [sessionId]: note ?? undefined },
            };
            return db[enrollment_id];
          }));
          await new Promise(setImmediate);
        },
        fail: async (message = "No connection") => {
          reject(new Error(message));
          await new Promise(setImmediate);
        },
      });
    }),
  });
  return { book, requests, db };
}
const status = (book, id, day = 7) => book.getMark(day, id).status;

test("a mark is on the screen right away, and saved with the new totals", async () => {
  const { book, requests } = setup();
  book.set(7, [{ studentId: 1, status: "late" }]);
  assert.deepEqual([status(book, 1), book.getMark(7, 1).state, book.getSummary().saving], ["late", "saving", 1]);
  assert.deepEqual(requests[0].marks, [{ enrollment_id: 1, status: "late" }]);
  await requests[0].answer();
  assert.deepEqual([status(book, 1), book.getMark(7, 1).state, book.getSummary().saving, book.getStudent(1).saves], ["late", "idle", 0, 1]);
  book.set(7, [{ studentId: 1, status: "late" }]); // the same again
  assert.equal(requests.length, 1);
});

test("fast taps wait for each other and go together", async () => {
  const { book, requests } = setup();
  book.set(7, [{ studentId: 1, status: "present" }]);
  book.set(7, [{ studentId: 2, status: "present" }]);
  book.set(7, [{ studentId: 3, status: "excused" }]);
  book.set(8, [{ studentId: 1, status: "absent" }]);
  book.set(7, [{ studentId: 2, status: "late" }]); // changed before it was sent
  assert.equal(requests.length, 1);
  await requests[0].answer();
  assert.deepEqual(requests[1].marks, [{ enrollment_id: 2, status: "late" }, { enrollment_id: 3, status: "excused" }]);
  await requests[1].answer();
  assert.deepEqual([requests[2].sessionId, requests[2].marks], [8, [{ enrollment_id: 1, status: "absent" }]]);
  await requests[2].answer();
  assert.deepEqual(book.getUnsaved(), []);
});

test("an older answer never replaces a newer change", async () => {
  const { book, requests, db } = setup();
  book.set(7, [{ studentId: 1, status: "present" }]);
  book.set(7, [{ studentId: 1, status: "absent" }]);
  await requests[0].answer();
  assert.equal(status(book, 1), "absent");
  await requests[1].answer();
  assert.deepEqual([status(book, 1), db[1].marks[7]], ["absent", "absent"]);
  // Back to the saved value while another one is on its way
  book.set(7, [{ studentId: 1, status: "late" }]);
  book.set(7, [{ studentId: 1, status: "absent" }]);
  await requests[2].answer();
  await requests[3].answer();
  assert.equal(db[1].marks[7], "absent");
});

test("a failed mark stays on the screen until it is saved", async () => {
  const { book, requests, db } = setup();
  book.set(7, [{ studentId: 1, status: "late" }, { studentId: 2, status: "present" }]);
  await requests[0].fail();
  assert.deepEqual([status(book, 1), book.getMark(7, 1).state, book.getMark(7, 1).message, book.getSummary().failed], ["late", "failed", "No connection", 2]);
  assert.deepEqual(book.getUnsaved()[0], { studentId: 1, title: "Day 7", status: "failed", message: "No connection" });
  assert.equal(await book.settle(), false);
  book.retryAll();
  await requests[1].answer();
  assert.deepEqual([db[1].marks[7], db[2].marks[7], book.getSummary().failed, await book.settle()], ["late", "present", 0, true]);
});

test("undo puts back every mark, and none if there was none", async () => {
  const { book, requests, db } = setup();
  const undo = book.set(7, [1, 2, 3].map((studentId) => ({ studentId, status: "present" })));
  await requests[0].answer();
  undo();
  await requests[1].answer();
  assert.deepEqual([db[1].marks[7], db[3].marks[7], status(book, 1), status(book, 3)], [undefined, "absent", null, "absent"]);
});

test("a note and a status don't erase each other", async () => {
  const { book, requests, db } = setup();
  book.set(7, [{ studentId: 3, note: "Fever" }]);
  assert.deepEqual(requests[0].marks, [{ enrollment_id: 3, note: "Fever" }]);
  assert.deepEqual([book.getMark(7, 3).status, book.getMark(7, 3).note], ["absent", "Fever"]);
  book.set(7, [{ studentId: 3, status: "excused" }]);
  await requests[0].answer();
  await requests[1].answer();
  assert.deepEqual([db[3].marks[7], db[3].notes[7]], ["excused", "Fever"]);
});

test("settle waits for what is being saved", async () => {
  const { book, requests } = setup();
  book.set(7, [{ studentId: 1, status: "late" }]);
  const settled = book.settle();
  await requests[0].answer();
  assert.equal(await settled, true);
});
