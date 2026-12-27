const keyOf = (sessionId, studentId) => `${sessionId}/${studentId}`;

/**
 * Keeps every attendance mark on screen and saves the ones that change, like ScoreBook does for scores.
 *
 * - Flask counts the totals and the rate. The ones here are its last answers.
 * - There is one request at a time, with everything that is waiting for one class day. So a tap is on the screen
 *   right away, "Mark all present" is one request, and an older answer can never replace a newer one.
 * - Marks that could not be saved stay on screen until they are saved.
 */
export class AttendanceBook {
  #save;
  #students = new Map(); // enrollment ID -> the student, with marks, notes and totals as Flask knows them
  #edits = new Map(); // key -> { sessionId, studentId, status?, note?, state, message }
  #isBusy = false;
  #views = new Map();
  #summary = { saving: 0, failed: 0, invalid: 0, typing: false };
  #listeners = new Set();
  #nameOfSession;

  /** `save(sessionId, marks)` returns the changed students. `nameOfSession` is for the list of unsaved marks. */
  constructor({ students, save, nameOfSession }) {
    this.#save = save;
    this.#nameOfSession = nameOfSession;
    for (const student of students) this.#students.set(student.enrollment_id, student);
  }

  subscribe = (listener) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  getSummary = () => this.#summary;

  /** The student with the totals of the last answer. */
  getStudent = (studentId) => this.#students.get(studentId);

  /** { status, note, state, message }. The state is idle, waiting, saving or failed. */
  getMark(sessionId, studentId) {
    const key = keyOf(sessionId, studentId);
    if (!this.#views.has(key)) {
      const { state = "idle", message = "", ...edit } = this.#edits.get(key) ?? {};
      const saved = this.#savedMark(sessionId, studentId);
      this.#views.set(key, { status: "status" in edit ? edit.status : saved.status, note: "note" in edit ? edit.note : saved.note, state, message });
    }
    return this.#views.get(key);
  }

  /** What is not safely stored: [{ studentId, title, status, message }] */
  getUnsaved() {
    return [...this.#edits.values()].map(({ sessionId, studentId, state, message }) => ({ studentId, title: this.#nameOfSession(sessionId), status: state, message }));
  }

  /**
   * Change the status, the note or both of one student or many: [{ studentId, status?, note? }]. Null removes it.
   * Returns a function that puts back and saves what was there before.
   */
  set(sessionId, changes) {
    const before = changes.map((change) => {
      const { status, note } = this.getMark(sessionId, change.studentId);
      return { studentId: change.studentId, ...("status" in change ? { status } : {}), ...("note" in change ? { note } : {}) };
    });
    for (const { studentId, ...change } of changes) this.#stage(sessionId, studentId, change);
    this.#publish();
    this.#pump();
    return () => this.set(sessionId, before);
  }

  retryAll() {
    for (const [key, edit] of this.#edits) if (edit.state === "failed") this.#setEdit(key, { ...edit, state: "waiting", message: "" });
    this.#publish();
    this.#pump();
  }

  /** Resolves once nothing is being saved. True if everything is stored. */
  async settle() {
    if (this.#summary.saving > 0) {
      await new Promise((resolve) => {
        const stop = this.subscribe(() => {
          if (this.#summary.saving > 0) return;
          stop();
          resolve();
        });
      });
    }
    return this.#edits.size === 0;
  }

  #savedMark(sessionId, studentId) {
    const { marks, notes } = this.#students.get(studentId);
    return { status: marks[sessionId] ?? null, note: notes[sessionId] ?? null };
  }

  #stage(sessionId, studentId, change) {
    const key = keyOf(sessionId, studentId);
    const old = this.#edits.get(key);
    const saved = this.#savedMark(sessionId, studentId);
    const isSame = Object.entries(change).every(([field, value]) => saved[field] === value);
    // While something is being saved or failed, Flask may know another value than the last answer
    if (isSame && !old) return;
    const { status, note } = { ...old, ...change };
    this.#setEdit(key, { sessionId, studentId, ...(status === undefined ? {} : { status }), ...(note === undefined ? {} : { note }), state: "waiting" });
  }

  #setEdit(key, edit) {
    this.#edits.set(key, edit);
    this.#views.delete(key);
  }

  async #pump() {
    if (this.#isBusy) return;
    const first = [...this.#edits.values()].find(({ state }) => state === "waiting");
    if (!first) return;
    this.#isBusy = true;
    const sent = new Map();
    for (const [key, edit] of [...this.#edits]) {
      if (edit.state !== "waiting" || edit.sessionId !== first.sessionId) continue;
      const saving = { ...edit, state: "saving" };
      sent.set(key, saving);
      this.#setEdit(key, saving);
    }
    this.#publish();

    let error = null;
    try {
      const marks = [...sent.values()].map(({ studentId, status, note }) => ({ enrollment_id: studentId, ...(status === undefined ? {} : { status }), ...(note === undefined ? {} : { note }) }));
      for (const student of await this.#save(first.sessionId, marks)) this.#students.set(student.enrollment_id, student);
    } catch (e) {
      error = e;
    }
    for (const [key, saving] of sent) {
      this.#views.delete(key);
      // If it was changed again while saving, the newer change stays in line
      if (this.#edits.get(key) !== saving) continue;
      if (error) this.#setEdit(key, { ...saving, state: "failed", message: error.message });
      else this.#edits.delete(key);
    }
    this.#isBusy = false;
    this.#publish();
    this.#pump();
  }

  #publish() {
    const states = [...this.#edits.values()].map(({ state }) => state);
    const failed = states.filter((state) => state === "failed").length;
    this.#summary = { saving: states.length - failed, failed, invalid: 0, typing: false };
    for (const listener of [...this.#listeners]) listener();
  }
}
