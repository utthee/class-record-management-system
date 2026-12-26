import assert from "node:assert/strict";
import { test } from "node:test";

import { ScoreBook } from "./scoreBook.js";

const ASSESSMENTS = { Quiz: { max_score: 50, weight: 0.4 }, Final: { max_score: 100, weight: 0.6 } };
const tick = () => new Promise((resolve) => setImmediate(resolve));

/** Stands in for the grade rules in Flask. The real ones are tested in Python. */
const gradeOf = ({ Quiz, Final }) => ({
  percentage: `Quiz ${Quiz}, Final ${Final}`,
  final_grade: "1.00",
  needs_review: [],
  missing: Object.entries({ Quiz, Final }).filter(([, score]) => score === null).map(([title]) => title),
});

/** A stand-in for Flask and the database. Requests wait until they are answered. */
function setup({ students = ["A"], scores = { Quiz: 25, Final: 50 }, limit } = {}) {
  const db = Object.fromEntries(students.map((id) => [id, { ...scores }]));
  const requests = [];
  const book = new ScoreBook({
    rows: students.map((id) => ({ student_id: id, ...scores, ...gradeOf(scores) })),
    assessments: ASSESSMENTS,
    limit,
    save: (payload) =>
      new Promise((resolve, reject) => {
        assert.ok(!("percentage" in payload), "Flask computes the percentage");
        requests.push({
          ...payload,
          ok: async () => {
            db[payload.student_id][payload.asmtId] = payload.asmtScore;
            resolve({ score: payload.asmtScore, ...gradeOf(db[payload.student_id]) });
            await tick();
          },
          fail: async () => {
            reject(new Error("Could not reach the server."));
            await tick();
          },
        });
      }),
  });
  const showsStoredGrade = (id) => assert.equal(book.getRow(id).percentage, gradeOf(db[id]).percentage);
  return { book, db, requests, showsStoredGrade };
}

test("a failed score is not counted until it is saved on retry", async () => {
  const { book, db, requests, showsStoredGrade } = setup();
  book.setScore("A", "Quiz", "50");
  await requests[0].fail();
  assert.equal(book.getCell("A", "Quiz").status, "failed");
  assert.equal(book.getCell("A", "Quiz").text, "50");

  book.setScore("A", "Final", "100");
  await requests[1].ok();
  assert.equal(book.getRow("A").percentage, "Quiz 25, Final 100");
  assert.equal(book.getRow("A").isPending, true);

  book.retry("A", "Quiz");
  await requests[2].ok();
  assert.deepEqual(db.A, { Quiz: 50, Final: 100 });
  assert.equal(book.getRow("A").isPending, false);
  showsStoredGrade("A");
  assert.deepEqual(book.getUnsaved(), []);
});

test("waiting scores of the same student are sent one at a time", async () => {
  const { book, requests, showsStoredGrade } = setup();
  book.setScore("A", "Quiz", "50");
  book.setScore("A", "Final", "100");
  assert.equal(requests.length, 1);
  await requests[0].ok();
  showsStoredGrade("A");
  assert.equal(requests.length, 2);
  await requests[1].ok();
  showsStoredGrade("A");
});

test("invalid scores are kept, flagged and never sent or counted", async () => {
  const { book, requests, showsStoredGrade } = setup();
  book.setScore("A", "Quiz", "60");
  assert.deepEqual(book.getCell("A", "Quiz"), { text: "60", status: "invalid", message: "Highest score is 50", isOldZero: false });
  assert.equal(requests.length, 0);
  showsStoredGrade("A");

  book.setScore("A", "Final", "80");
  await requests[0].ok();
  showsStoredGrade("A");
  assert.deepEqual(book.getUnsaved().map((c) => [c.title, c.status]), [["Quiz", "invalid"]]);
});

test("changing a score while it is being saved also saves the new one", async () => {
  const { book, db, requests, showsStoredGrade } = setup();
  book.setScore("A", "Quiz", "30");
  book.setScore("A", "Quiz", "25"); // back to the first value while 30 is on its way
  assert.equal(requests.length, 1);
  await requests[0].ok();
  assert.equal(requests.length, 2);
  await requests[1].ok();
  assert.equal(db.A.Quiz, 25);
  showsStoredGrade("A");
});

test("paste saves every cell, and undo saves the originals again", async () => {
  const students = ["A", "B", "C", "D", "E", "F"];
  const { book, db, requests, showsStoredGrade } = setup({ students });
  const undo = book.setScores(students.map((studentId, i) => ({ studentId, title: "Quiz", text: String(10 + i) })));
  assert.equal(requests.length, 4, "only four students are saved at once");
  for (let i = 0; i < requests.length; i++) await requests[i].ok();
  assert.deepEqual(students.map((id) => db[id].Quiz), [10, 11, 12, 13, 14, 15]);

  undo();
  for (let i = 6; i < requests.length; i++) await requests[i].ok();
  assert.deepEqual(students.map((id) => db[id].Quiz), [25, 25, 25, 25, 25, 25]);
  students.forEach(showsStoredGrade);
});

test("undo works when only some cells were cleared", async () => {
  const { book, db, requests, showsStoredGrade } = setup({ students: ["A", "B"] });
  const undo = book.setScores([
    { studentId: "A", title: "Quiz", text: "" },
    { studentId: "B", title: "Quiz", text: "" },
  ]);
  assert.equal(requests[0].asmtScore, null);
  await requests[0].ok();
  await requests[1].fail();
  assert.deepEqual([db.A.Quiz, db.B.Quiz], [null, 25]);
  assert.equal(book.getRow("A").isIncomplete, true);

  undo();
  for (let i = 2; i < requests.length; i++) await requests[i].ok();
  assert.deepEqual([db.A.Quiz, db.B.Quiz], [25, 25]);
  assert.deepEqual(book.getUnsaved(), []);
  showsStoredGrade("A");
});

test("a missing score and a 0 are different", async () => {
  const { book, db, requests } = setup({ scores: { Quiz: 0, Final: null } });
  assert.deepEqual([book.getCell("A", "Quiz").text, book.getCell("A", "Final").text], ["0", ""]);
  const undo = book.setScores([{ studentId: "A", title: "Quiz", text: "" }]);
  await requests[0].ok();
  book.setScore("A", "Final", "0");
  await requests[1].ok();
  assert.deepEqual(db.A, { Quiz: null, Final: 0 });
  assert.equal(book.getCell("A", "Final").text, "0");

  undo();
  await requests[2].ok();
  assert.deepEqual(db.A, { Quiz: 0, Final: 0 });
  assert.equal(book.getRow("A").isIncomplete, false);
});

test("a score that did not change is not sent", () => {
  const { book, requests } = setup();
  book.setScore("A", "Quiz", "25");
  book.setScore("A", "Quiz", "25.0");
  assert.equal(requests.length, 0);

  const blank = setup({ scores: { Quiz: null, Final: 50 } });
  blank.book.setScore("A", "Quiz", " ");
  assert.equal(blank.requests.length, 0);
});

test("only the changed cell gets a new snapshot", () => {
  const { book } = setup({ students: ["A", "B"] });
  const other = book.getCell("B", "Quiz");
  const otherRow = book.getRow("B");
  book.setScore("A", "Quiz", "30");
  assert.equal(book.getCell("B", "Quiz"), other);
  assert.equal(book.getRow("B"), otherRow);
});

test("the leave warning counts typing", () => {
  const { book } = setup();
  book.setTyping(true);
  assert.equal(book.getSummary().typing, true);
});

test("a stored score that is out of range is pointed out, not changed", () => {
  const { book, requests } = setup({ scores: { Quiz: 60, Final: 50 } });
  assert.deepEqual(book.getCell("A", "Quiz"), { text: "60", status: "check", message: "Highest score is 50", isOldZero: false });
  assert.deepEqual(book.getUnsaved(), []);
  assert.equal(requests.length, 0);
});

test("an old zero leaves the review when it changes, and undo brings it back", async () => {
  const row = { student_id: "A", Quiz: 0, Final: 50, percentage: "30.00", final_grade: "5.00", missing: [], needs_review: ["Quiz"] };
  const sent = [];
  const book = new ScoreBook({
    rows: [row],
    assessments: ASSESSMENTS,
    save: async (payload) => {
      sent.push(payload);
      return { ...row, score: payload.asmtScore, needs_review: payload.needs_review ? ["Quiz"] : [] };
    },
  });
  assert.deepEqual(book.getOldZeros(), [{ studentId: "A", title: "Quiz" }]);
  assert.equal(book.getCell("A", "Quiz").isOldZero, true);

  const undo = book.setScores([{ studentId: "A", title: "Quiz", text: "" }]);
  await tick();
  assert.deepEqual(book.getOldZeros(), []);
  undo();
  await tick();
  assert.deepEqual(sent.map(({ asmtScore, needs_review }) => [asmtScore, needs_review]), [[null, undefined], [0, true]]);
  assert.deepEqual(book.getOldZeros(), [{ studentId: "A", title: "Quiz" }]);
});
