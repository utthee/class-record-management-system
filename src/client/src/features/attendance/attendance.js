/** Attendance on the screen. Flask counts everything again, and has the rules in attendance_rules.py. */
import { count } from "../../lib/count.js";

/** In the order of the buttons. `key` is also the letter in the table and on the keyboard. */
export const STATUSES = [
  { value: "present", label: "Present", key: "P", chosen: "bg-good text-white", tint: "bg-good-tint text-good" },
  { value: "late", label: "Late", key: "L", chosen: "bg-warn text-white", tint: "bg-warn-tint text-warn" },
  { value: "absent", label: "Absent", key: "A", chosen: "bg-bad text-white", tint: "bg-bad-tint text-bad" },
  { value: "excused", label: "Excused", key: "E", chosen: "bg-ink-soft text-white", tint: "bg-hover text-ink" },
];
export const NOT_MARKED = "Not marked";
export const JOINED_LATER = "Joined later"; // on a day from before the student joined, without a mark
export const statusOf = (value) => STATUSES.find((status) => status.value === value);

const day = (isoDate, options) => new Date(`${isoDate}T00:00`).toLocaleDateString("en-PH", options);

/** "Thu, Oct 1, 2026, Lab" */
export const sessionName = ({ held_on, label }) =>
  [day(held_on, { weekday: "short", month: "short", day: "numeric", year: "numeric" }), label].filter(Boolean).join(", ");

/** "Oct 1", above a column. The label is below it. */
export const shortDay = ({ held_on }) => day(held_on, { month: "short", day: "numeric" });

/** The date of today on this computer, as 2026-10-01. */
export function today(now = new Date()) {
  const two = (number) => String(number).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** If a student joined the class after this class day. Without a date, they were there from the start. ISO dates can be compared as text. */
export const isBefore = (session, { joined_on }) => joined_on !== null && session.held_on < joined_on;

/**
 * Who "Mark all present" marks: everybody without a mark, so exceptions stay. Students who joined later are
 * skipped. The teacher can still mark them one by one.
 */
export function forAllPresent(session, students, statusFor) {
  const unmarked = students.filter((student) => !statusFor(student));
  return { marked: unmarked.filter((student) => !isBefore(session, student)), skipped: unmarked.filter((student) => isBefore(session, student)) };
}

/** The result in the grade: "87.50%", "Excused" if nothing else is marked, or "Not marked". */
export const rateText = ({ percentage, is_marked }) => (percentage !== null ? `${percentage}%` : is_marked ? "Excused" : NOT_MARKED);

const WARNINGS = { near: "near the limit", at: "at the limit", over: "over the limit" };

/** "4 absences, over the limit of 3", or null. */
export const warningText = ({ absent, warning }, limit) =>
  (warning ? `${count(absent, "absence")}, ${WARNINGS[warning]} of ${limit}` : null);

// ---- The settings

export const toPercentText = (fraction) => String(Math.round(fraction * 10000) / 100);
const isNumber = (text) => /^(\d+\.?\d{0,2}|\.\d{1,2})$/.test(text.trim());

/** { late, limit, isCounted, weight, keepTotal } for the form. */
export const toForm = ({ settings, category }) => ({
  late: String(settings.late_percent),
  limit: settings.absence_limit === null ? "" : String(settings.absence_limit),
  isCounted: category !== null,
  weight: category === null ? "10" : toPercentText(category.weight),
  keepTotal: true,
});

export function settingErrors({ late, limit, isCounted, weight }) {
  return {
    late: isNumber(late) && Number(late) <= 100 ? undefined : "Enter a number from 0 to 100",
    limit: limit.trim() === "" || (/^\d+$/.test(limit.trim()) && Number(limit) >= 1 && Number(limit) <= 365) ? undefined : "Enter a whole number from 1 to 365, or leave it empty",
    weight: !isCounted || (isNumber(weight) && Number(weight) > 0 && Number(weight) <= 100) ? undefined : "Enter a weight above 0 and up to 100",
  };
}

/** Only what changed is sent, so the rest stays as it is, also if it was changed somewhere else. */
export function toSettings(form, saved) {
  const before = toForm(saved);
  const isWeightChanged = form.isCounted !== before.isCounted || (form.isCounted && form.weight.trim() !== before.weight);
  return {
    ...(form.late.trim() === before.late ? {} : { late_percent: Number(form.late) }),
    ...(form.limit.trim() === before.limit ? {} : { absence_limit: form.limit.trim() === "" ? null : Number(form.limit) }),
    ...(isWeightChanged ? { weight: form.isCounted ? Math.round(Number(form.weight) * 100) / 10000 : null, keep_total: form.keepTotal } : {}),
  };
}

/** The total of all weights if the other categories stay as they are, in percent. */
export function totalWith(form, { category, total_weight }) {
  const others = total_weight - (category?.weight ?? 0);
  return Math.round(others * 10000 + (form.isCounted && isNumber(form.weight) ? Number(form.weight) * 100 : 0)) / 100;
}
