import assert from "node:assert/strict";
import { test } from "node:test";
import { examsIn, groupByCategory, shareText, totalWeight } from "../../lib/assessments.js";
import { categoryErrors, formTotal, gradeText, highestTotal, moved, toBody, toFormCategory } from "./categoryForm.js";

const item = (id, changes) => ({ id, title: `T${id}`, type: "Exam", date_given: "2026-10-01", max_score: 50, category_id: 1, is_counted: true, share: 0.1, ...changes });
const CATEGORIES = [{ id: 1, name: "Quizzes", weight: 0.25, counting: "points" }, { id: 2, name: "Exams", weight: 0.65, counting: "equal" }];
const form = () => CATEGORIES.map(toFormCategory);

test("groups by category in their order, and shows empty ones if asked", () => {
  const work = { categories: CATEGORIES, assessments: [item(1, { date_given: "2026-11-01" }), item(2), item(3, { is_counted: false })] };
  const [group, ...rest] = groupByCategory(work);
  assert.deepEqual([group.category.name, group.items.map(({ id }) => id), rest], ["Quizzes", [2, 3, 1], []]);
  assert.equal(groupByCategory(work, { showsEmpty: true }).length, 2);
  assert.equal(totalWeight(CATEGORIES), 90);
  assert.equal(examsIn(group.items).length, 2);
});

test("says how much of the grade an assessment is", () => {
  const of = (share, is_counted = true) => shareText({ share, is_counted });
  assert.deepEqual([of(0.0833), of(0.25), of(0.125), of(0.0042), of(0.00001), of(0, false)], ["about 8%", "25%", "12.5%", "about 0.4%", "about 0%", "Not counted"]);
});

test("checks the categories of a form", () => {
  const [first, second] = form();
  assert.deepEqual(Object.values(categoryErrors([first, second])).filter(Boolean), []);
  const wrong = [{ ...first, weight: "x" }, { ...second, name: "quizzes " }, { ...toFormCategory(), weight: "5" }];
  assert.deepEqual(categoryErrors(wrong), { name0: undefined, weight0: "Enter a number above 0", name1: "Another category has this name", weight1: undefined, name2: "Enter a name", weight2: undefined });
  const errorOf = (weight) => categoryErrors([{ ...first, weight }]).weight0;
  for (const text of ["0", "-1", "abc", "1e1"]) assert.equal(errorOf(text), "Enter a number above 0");
  assert.deepEqual([errorOf(""), errorOf("1.234"), errorOf("101"), errorOf("100")], ["Enter a weight", "Use up to two decimals", "This can't be more than 100%", undefined]);
});

test("adds up what is typed", () => {
  const typed = (...weights) => weights.map((weight) => ({ ...toFormCategory({ name: weight }), weight }));
  assert.equal(formTotal(typed("33.33", "33.33", "33.34", "", "x")), 100);
  assert.equal(formTotal(form()), 90);
  assert.deepEqual([highestTotal(90), highestTotal(130)], [100, 130]);
});

test("a weight that was not touched is sent exactly as it was", () => {
  const long = toFormCategory({ id: 7, name: "Lab ", weight: 0.123456789 });
  assert.equal(long.weight, "12.35");
  assert.deepEqual(toBody([long]), [{ id: 7, name: "Lab", weight: 0.123456789, counting: "points" }]);
  assert.equal(toBody([{ ...long, weight: "12.3" }])[0].weight, 0.123);
  const high = toFormCategory({ id: 8, name: "Old", weight: 1.3 });
  assert.equal(categoryErrors([high]).weight0, undefined);
  assert.equal(categoryErrors([{ ...high, weight: "120" }]).weight0, undefined);
  assert.equal(categoryErrors([{ ...high, weight: "131" }]).weight0, "This can't be more than 130%");
});

test("moves a category, and shows a grade in one line", () => {
  assert.deepEqual(moved(["a", "b", "c"], 2, -1), ["a", "c", "b"]);
  assert.equal(gradeText({ percentage: "84.55", final_grade: "INC", grade_so_far: "1.75", is_incomplete: true }), "84.55% so far, INC (1.75 so far)");
  assert.equal(gradeText({ percentage: null, final_grade: "INC", grade_so_far: null, is_incomplete: true }), "INC, nothing scored yet");
});
