import { parseScore } from "./grades.js";

const SAVED_NOTICE_MS = 2000;
const keyOf = (studentId, title) => `${studentId}\n${title}`;
const toText = (value) => (value === null || value === undefined ? "" : String(value));

/**
 * Keeps every score on screen and saves the ones that change.
 *
 * - Flask computes every percentage and GWA. The ones here are its last answers.
 * - Scores of one student are saved one at a time, so an older answer can never
 *   replace a newer one.
 * - Invalid and failed scores stay on screen until they are fixed or retried.
 */
export class ScoreBook {
  #assessments;
  #save;
  #limit;
  #saved = new Map(); // student id -> { [title]: score }, null when not scored
  #grades = new Map(); // student id -> { percentage, gwa, isIncomplete }
  #edits = new Map(); // cell key -> { studentId, title, text, value, status, message }
  #busy = new Map(); // student id -> title being saved
  #unsure = new Set(); // failed cells: the server may still have stored them
  #cellViews = new Map();
  #rowViews = new Map();
  #summary = { saving: 0, failed: 0, invalid: 0, typing: false };
  #typing = false;
  #listeners = new Set();

  constructor({ rows, assessments, save, limit = 4 }) {
    this.#assessments = assessments;
    this.#save = save;
    this.#limit = limit;
    for (const row of rows) {
      const scores = Object.fromEntries(Object.keys(assessments).map((title) => [title, row[title] ?? null]));
      this.#saved.set(row.student_id, scores);
      this.#setGrade(row.student_id, row);
    }
  }

  subscribe = (listener) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  /**
   * { text, status, message } where status is idle, waiting, saving, saved,
   * failed or invalid. "check" is a stored score that is out of range, which can
   * happen with old records or after lowering the highest score.
   */
  getCell(studentId, title) {
    const key = keyOf(studentId, title);
    if (!this.#cellViews.has(key)) {
      const edit = this.#edits.get(key);
      const text = edit ? edit.text : toText(this.#saved.get(studentId)[title]);
      const problem = edit ? null : parseScore(text, this.#assessments[title].max_score).error;
      this.#cellViews.set(key, {
        text,
        status: edit?.status ?? (problem ? "check" : "idle"),
        message: edit?.message ?? problem ?? "",
      });
    }
    return this.#cellViews.get(key);
  }

  /**
   * { percentage, gwa, isIncomplete, isPending }. The grade is null if nothing is
   * scored. isPending means a change is not saved, so it is not counted yet.
   */
  getRow(studentId) {
    if (!this.#rowViews.has(studentId)) {
      const isPending = [...this.#edits.values()].some((edit) => edit.studentId === studentId && edit.status !== "saved");
      this.#rowViews.set(studentId, { ...this.#grades.get(studentId), isPending });
    }
    return this.#rowViews.get(studentId);
  }

  getSummary = () => this.#summary;

  /** Every score that is not safely stored: [{ studentId, title, status, message }] */
  getUnsaved() {
    return [...this.#edits.values()]
      .filter((edit) => edit.status !== "saved")
      .map(({ studentId, title, status, message }) => ({ studentId, title, status, message }));
  }

  setTyping(typing) {
    if (this.#typing === typing) return;
    this.#typing = typing;
    this.#publish();
  }

  setScore(studentId, title, text) {
    this.#stage(studentId, title, text);
    this.#publish();
    this.#pump();
  }

  /**
   * Change many cells at once, as in paste, clear and fill.
   * Returns a function that puts back and saves the scores from before.
   */
  setScores(changes) {
    const before = changes.map(({ studentId, title }) => ({ studentId, title, text: this.#lastGoodText(studentId, title) }));
    const apply = (list) => {
      for (const { studentId, title, text } of list) this.#stage(studentId, title, text);
      this.#publish();
      this.#pump();
    };
    apply(changes);
    return () => apply(before);
  }

  retry(studentId, title) {
    const edit = this.#edits.get(keyOf(studentId, title));
    if (edit?.status === "failed") this.setScore(studentId, title, edit.text);
  }

  retryAll() {
    for (const { studentId, title, status } of this.getUnsaved()) {
      if (status === "failed") this.retry(studentId, title);
    }
  }

  #setGrade(studentId, { percentage, gwa, missing }) {
    this.#grades.set(studentId, { percentage, gwa, isIncomplete: missing.length > 0 });
  }

  #lastGoodText(studentId, title) {
    const edit = this.#edits.get(keyOf(studentId, title));
    const isGood = edit && edit.status !== "invalid";
    return isGood ? edit.text : toText(this.#saved.get(studentId)[title]);
  }

  #stage(studentId, title, text) {
    const key = keyOf(studentId, title);
    const { value, error } = parseScore(text, this.#assessments[title].max_score);
    if (error) {
      this.#setEdit(key, { studentId, title, text: String(text).trim(), status: "invalid", message: error });
      return;
    }

    const isSame = value === this.#saved.get(studentId)[title];
    const isBeingSaved = this.#busy.get(studentId) === title;
    if (isSame && !isBeingSaved && !this.#unsure.has(key)) this.#deleteEdit(key, studentId);
    else this.#setEdit(key, { studentId, title, text: toText(value), value, status: "waiting" });
  }

  #setEdit(key, edit) {
    // Moving to the end keeps the oldest change first in line
    this.#edits.delete(key);
    this.#edits.set(key, edit);
    this.#cellViews.delete(key);
    this.#rowViews.delete(edit.studentId);
  }

  #deleteEdit(key, studentId) {
    this.#edits.delete(key);
    this.#cellViews.delete(key);
    this.#rowViews.delete(studentId);
  }

  #pump() {
    for (const [key, edit] of [...this.#edits]) {
      if (this.#busy.size >= this.#limit) return;
      if (edit.status === "waiting" && !this.#busy.has(edit.studentId)) this.#send(key, edit);
    }
  }

  async #send(key, waiting) {
    const { studentId, title, value } = waiting;
    const edit = { ...waiting, status: "saving" };
    this.#edits.set(key, edit);
    this.#cellViews.delete(key);
    this.#busy.set(studentId, title);
    this.#publish();

    let error = null;
    try {
      const saved = await this.#save({ student_id: studentId, asmtId: title, asmtScore: value });
      this.#saved.get(studentId)[title] = saved.score;
      this.#setGrade(studentId, saved);
      this.#unsure.delete(key);
    } catch (e) {
      error = e;
      this.#unsure.add(key);
    }

    this.#busy.delete(studentId);
    this.#rowViews.delete(studentId);
    // If the score was changed again while saving, the newer change stays in line
    if (this.#edits.get(key) === edit) {
      if (error) {
        this.#setEdit(key, { ...edit, status: "failed", message: error.message });
      } else {
        const done = { ...edit, text: toText(this.#saved.get(studentId)[title]), status: "saved" };
        this.#setEdit(key, done);
        setTimeout(() => {
          if (this.#edits.get(key) !== done) return;
          this.#deleteEdit(key, studentId);
          this.#publish();
        }, SAVED_NOTICE_MS);
      }
    }
    this.#publish();
    this.#pump();
  }

  #publish() {
    const count = (...statuses) => [...this.#edits.values()].filter((edit) => statuses.includes(edit.status)).length;
    this.#summary = {
      saving: count("waiting", "saving"),
      failed: count("failed"),
      invalid: count("invalid"),
      typing: this.#typing,
    };
    for (const listener of this.#listeners) listener();
  }
}
