/** The categories of a class in a form. */
import { required } from "../../lib/formRules.js";
import { soFar } from "../../lib/labels.js";

/** 0.25 and "25" describe the same share. Two decimals are shown. */
const toPercentText = (fraction) => String(Math.round(fraction * 10000) / 100);
const toFraction = (text) => Math.round(Number(text) * 100) / 10000;

let lastKey = 0;
/** `key` stays the same while the list is reordered. `saved` is the weight in Flask, which can have more decimals. */
export function toFormCategory({ id = null, name = "", weight = null, counting = "points", is_attendance = false } = {}) {
  lastKey += 1;
  return { key: `c${lastKey}`, id, name, saved: weight, weight: weight === null ? "" : toPercentText(weight), counting, isAttendance: is_attendance };
}

/** A weight that was not touched is sent as it was. */
const weightOf = ({ weight, saved }) => (saved !== null && weight.trim() === toPercentText(saved) ? saved : toFraction(weight));

function weightError({ weight, saved }) {
  const missing = required(weight, "Enter a weight");
  if (missing) return missing;
  const text = weight.trim();
  if (saved !== null && text === toPercentText(saved)) return undefined;
  if (!/^(\d+\.?\d*|\.\d+)$/.test(text) || !(Number(text) > 0)) return "Enter a number above 0";
  if (/\.\d{3,}$/.test(text)) return "Use up to two decimals";
  const highest = Math.max(100, (saved ?? 0) * 100);
  return Number(text) > highest ? `This can't be more than ${Math.round(highest * 100) / 100}%` : undefined;
}

/** The total of a form as a percentage. What is not a number yet counts as 0. */
export const formTotal = (categories) =>
  Math.round(categories.reduce((sum, item) => sum + (weightError(item) ? 0 : weightOf(item)), 0) * 10000) / 100;

/** The total can go up to 100%. A class that was above it already can only go down. */
export const highestTotal = (savedTotal) => Math.max(100, savedTotal);

/** Messages as name0, weight0, name1 and so on. */
export function categoryErrors(categories) {
  const names = categories.map(({ name }) => name.trim().toLowerCase());
  const errors = {};
  categories.forEach((item, index) => {
    errors[`name${index}`] = required(item.name, "Enter a name") ?? (names.indexOf(names[index]) < index ? "Another category has this name" : undefined);
    errors[`weight${index}`] = weightError(item);
  });
  return errors;
}

/** The categories as Flask reads them. */
export const toBody = (categories) => categories.map((item) => ({ id: item.id, name: item.name.trim(), weight: weightOf(item), counting: item.counting }));

export function moved(list, index, step) {
  const next = [...list];
  next.splice(index + step, 0, ...next.splice(index, 1));
  return next;
}

/** "84.55%, 1.75", "84.55% so far, INC (1.75 so far)" or "INC, nothing scored yet", for the lists of old and new grades. */
export function gradeText({ percentage, final_grade, grade_so_far, is_incomplete }) {
  if (!is_incomplete) return `${percentage}%, ${final_grade}`;
  return percentage === null ? `${final_grade}, nothing scored yet` : `${soFar(`${percentage}%`)}, ${final_grade} (${soFar(grade_so_far)})`;
}
