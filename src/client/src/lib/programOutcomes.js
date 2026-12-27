/** How program outcomes (POs) are shown. Flask calculates every result. */

const list = (codes) => codes.map((code) => `LO${code}`).join(", ");
export const count = (number, one, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;

/** Why a teacher sees no program outcomes, or only old ones. */
export const NEEDS_SETUP = "An admin has to link this course to its programs first. Then their outcomes are shown here. Grades already work.";

/** "LO1", "LO1 and LO2", or "LO1, LO2 and LO3" */
export const listOutcomes = (codes) =>
  codes.length < 2 ? list(codes) : `${list(codes.slice(0, -1))} and ${list(codes.slice(-1))}`;

/** Learning outcomes that support no PO of any program. */
export function unlinkedOutcomes({ learning_outcomes, programs }) {
  const linked = new Set(programs.flatMap(({ outcomes }) => outcomes.flatMap((outcome) => outcome.linked)));
  return learning_outcomes.map(({ code }) => code).filter((code) => !linked.has(code));
}

/** The POs of one learning outcome per program: "BSCS PO1, PO3" */
export function linkedPrograms(programs, code) {
  return programs
    .map((program) => ({ code: program.code, outcomes: program.outcomes.filter(({ linked }) => linked.includes(code)) }))
    .filter(({ outcomes }) => outcomes.length > 0)
    .map((program) => `${program.code} ${program.outcomes.map((outcome) => outcome.code).join(", ")}`);
}

/** The same data with one link added or removed. */
export function withLink(programs, outcomeId, code, isLinked) {
  return programs.map((program) => ({
    ...program,
    outcomes: program.outcomes.map((outcome) => {
      if (outcome.id !== outcomeId) return outcome;
      const others = outcome.linked.filter((linked) => linked !== code);
      return { ...outcome, linked: isLinked ? [...others, code].sort((a, b) => a - b) : others };
    }),
  }));
}

/** Why an outcome can't be deleted or deactivated, or null if it can. Flask checks this again. */
export function blockedReason(action, outcome, program) {
  // General education has no program, and can have no outcomes at all
  const isLastActive = program.id !== null && outcome.is_active && program.outcomes.filter(({ is_active }) => is_active).length === 1;
  if (isLastActive && action !== "activate") {
    return `${outcome.code} is the last active outcome of ${program.code}. A program needs at least one, so add or activate another one first.`;
  }
  if (action === "delete" && outcome.link_count > 0) {
    return `${outcome.code} is linked to ${count(outcome.link_count, "learning outcome")} in classes. You can deactivate it instead. Its links are kept, but it is not shown or counted anymore.`;
  }
  if (action === "delete" && outcome.deleted_link_count > 0) {
    return `${outcome.code} is linked in a deleted class, which can still be restored. You can deactivate it instead.`;
  }
  if (action === "delete" && outcome.course_link_count > 0) {
    return `${outcome.code} is linked to the default learning outcomes of a course. You can deactivate it instead, or remove it from the course first.`;
  }
  return null;
}

/** "Linked to 2 learning outcomes in classes and 1 default outcome of courses" */
export function usedBy({ link_count, course_link_count }) {
  const places = [
    link_count > 0 && `${count(link_count, "learning outcome")} in classes`,
    course_link_count > 0 && `${count(course_link_count, "default outcome")} of courses`,
  ].filter(Boolean);
  return places.length === 0 ? "Not linked yet" : `Linked to ${places.join(" and ")}`;
}

/** What identifies a program in a list to choose from. General education (GE) has no ID. */
export const groupKey = ({ id }) => String(id ?? "ge");

/** The IDs of all outcomes after moving one of them a step up (-1) or down (1). */
export function moved(outcomes, id, step) {
  const ids = outcomes.map((outcome) => outcome.id);
  const from = ids.indexOf(id);
  [ids[from], ids[from + step]] = [ids[from + step], ids[from]];
  return ids;
}
