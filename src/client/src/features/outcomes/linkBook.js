import { withLink } from "../../lib/programOutcomes.js";

const keyOf = (outcome, learningOutcome) => `${outcome.id}/${learningOutcome.code}`;

/**
 * Keeps the ticks on the Outcomes page and saves every change, like ScoreBook does for scores.
 *
 * - Quick changes of one box are sent one after another, so the last one always wins.
 * - A tick that could not be saved stays on the screen until Retry works. Flask may still have stored it, so
 *   changing it back is sent too.
 */
export class LinkBook {
  #saved; // the programs with the links that Flask has
  #shown; // the same with every change on the screen
  #save;
  #onError;
  #edits = new Map(); // key -> { outcome, learningOutcome, isLinked, state, message }
  #running = new Set();
  #summary = { saving: 0, failed: 0, invalid: 0, typing: false };
  #listeners = new Set();

  /** `save(learningOutcome, outcome, isLinked)` sends one link. `onError(edit)` is told why one failed. */
  constructor({ programs, save, onError = () => {} }) {
    this.#saved = this.#shown = programs;
    this.#save = save;
    this.#onError = onError;
  }

  subscribe = (listener) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  getSummary = () => this.#summary;

  getPrograms = () => this.#shown;

  /** What is not safely stored: [{ studentId, title, status, message }], where studentId is the code of the LO. */
  getUnsaved() {
    return [...this.#edits.values()].map(({ outcome, learningOutcome, state, message }) => ({ studentId: learningOutcome.code, title: outcome.code, status: state, message }));
  }

  setLink = (outcome, learningOutcome, isLinked) => {
    const key = keyOf(outcome, learningOutcome);
    this.#edits.set(key, { outcome, learningOutcome, isLinked, state: "waiting", message: "" });
    this.#publish();
    this.#run(key);
  };

  retryAll() {
    const failed = [...this.#edits].filter(([, { state }]) => state === "failed");
    for (const [key, edit] of failed) this.#edits.set(key, { ...edit, state: "waiting", message: "" });
    this.#publish();
    for (const [key] of failed) this.#run(key);
  }

  async #run(key) {
    if (this.#running.has(key)) return;
    this.#running.add(key);
    while (this.#edits.get(key)?.state === "waiting") {
      const saving = { ...this.#edits.get(key), state: "saving" };
      const { outcome, learningOutcome, isLinked } = saving;
      this.#edits.set(key, saving);
      let error = null;
      try {
        await this.#save(learningOutcome, outcome, isLinked);
        this.#saved = withLink(this.#saved, outcome.id, learningOutcome.code, isLinked);
      } catch (e) {
        error = e;
      }
      // If it was changed again while saving, the newer change is sent next
      if (this.#edits.get(key) === saving) {
        if (error) {
          this.#edits.set(key, { ...saving, state: "failed", message: error.message });
          this.#onError(this.#edits.get(key));
        } else this.#edits.delete(key);
      }
      this.#publish();
    }
    this.#running.delete(key);
  }

  #publish() {
    const edits = [...this.#edits.values()];
    const failed = edits.filter(({ state }) => state === "failed").length;
    this.#summary = { ...this.#summary, saving: edits.length - failed, failed };
    this.#shown = edits.reduce((programs, { outcome, learningOutcome, isLinked }) => withLink(programs, outcome.id, learningOutcome.code, isLinked), this.#saved);
    for (const listener of [...this.#listeners]) listener();
  }
}
