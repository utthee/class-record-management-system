/** Courses: how they are found and shown. */
import { termLabel } from "./classes.js";
import { required } from "./formRules.js";

export const courseUrl = ({ id }, page = "") => `/admin/courses/${id}${page}`;

export const TYPES = [
  { value: "major", label: "Major" },
  { value: "service", label: "Service" },
  { value: "elective", label: "Elective" },
  { value: "ge", label: "General education" },
];
export const typeName = (type) => TYPES.find(({ value }) => value === type)?.label ?? type;

/** Why a course is in the list "Needs attention". */
export const ATTENTION = {
  review: "Needs review",
  setup: "Needs setup",
  names: "Different names",
  swapped: "Maybe swapped",
};

const clean = (text) => text.trim().toLowerCase();

/** A class in one line: "Section CS1A, 1st Semester, A.Y. 2026-2027, by Ana Cruz" */
export const classLine = (item) => `Section ${item.section_code}, ${termLabel(item)}, by ${item.teacher}${item.is_deleted ? " (deleted)" : ""}`;

/** The outcomes of a default learning outcome: "BSCS PO1, PO3" per program. `groups` are the active outcomes. */
export function linkedOutcomes(groups, ids) {
  const found = groups
    .map(({ code, outcomes }) => ({ code, codes: outcomes.filter(({ id }) => ids.includes(id)).map((outcome) => outcome.code) }))
    .filter(({ codes }) => codes.length > 0)
    .map(({ code, codes }) => `${code} ${codes.join(", ")}`);
  const known = new Set(groups.flatMap(({ outcomes }) => outcomes.map(({ id }) => id)));
  const others = ids.filter((id) => !known.has(id)).length;
  if (others > 0) found.push(`${others} that can't be used now`);
  return found.length === 0 ? "Not linked yet" : `Linked to ${found.join("; ")}`;
}

/** What is wrong with the default learning outcomes, as outcome0, outcome1 and so on. */
export function defaultErrors(outcomes) {
  const texts = outcomes.map(({ description }) => clean(description));
  return Object.fromEntries(texts.map((text, index) => [
    `outcome${index}`,
    required(text, "Describe this outcome, or remove it") ?? (texts.indexOf(text) < index ? "This is the same as another outcome" : undefined),
  ]));
}

const SHOWN = 8;

/** The courses that match what was typed. Codes that start with it come first. { shown, more } */
export function findCourses(courses, search) {
  const words = clean(search).split(/\s+/);
  const matches = courses.filter(({ code, name }) => words.every((word) => clean(`${code} ${name ?? ""}`).includes(word)));
  const startsWith = ({ code }) => (clean(code).startsWith(clean(search)) ? 0 : 1);
  matches.sort((a, b) => startsWith(a) - startsWith(b));
  return { shown: matches.slice(0, SHOWN), more: Math.max(0, matches.length - SHOWN) };
}

/** What is wrong with the course of a class form. `course` is the chosen one, or undefined. */
export function courseErrors({ isNewCourse, courseId, courseCode, courseName }, courses) {
  if (isNewCourse) {
    const exists = courses.some(({ code }) => clean(code) === clean(courseCode));
    return {
      courseCode: required(courseCode, "Enter the course code") ?? (exists ? "This course is already in the list. Choose it instead" : undefined),
      courseName: required(courseName, "Enter the course name"),
    };
  }
  const course = courses.find(({ id }) => id === courseId);
  if (!course) return { courseId: "Choose a course, or add a new one" };
  return { courseName: course.name === null ? required(courseName, "Enter the name of this course") : undefined };
}

/** What Flask needs to know about the course. */
export const courseBody = ({ isNewCourse, courseId, courseCode, courseName }) =>
  isNewCourse ? { new_course: { code: courseCode.trim(), name: courseName.trim() } } : { course_id: courseId, course_name: courseName.trim() || null };

/** The year a curriculum started, as a number. Undefined if it is not one. */
export function readYear(text) {
  const year = /^\d{4}$/.test(text.trim()) ? Number(text) : 0;
  return year >= 1950 && year <= 2100 ? year : undefined;
}
