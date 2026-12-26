const SEMESTER_ORDER = { "1st Semester": 1, "2nd Semester": 2, "Summer Term": 3 };

/** Group classes by school term, newest term first. */
export function groupClassesByTerm(classes) {
  const terms = new Map();
  for (const item of classes) {
    const key = `${item.academic_year} ${item.semester}`;
    if (!terms.has(key)) {
      terms.set(key, { key, year: item.academic_year, order: SEMESTER_ORDER[item.semester] ?? 0, classes: [] });
    }
    terms.get(key).classes.push(item);
  }

  const byCode = (a, b) =>
    a.subject_code.localeCompare(b.subject_code) || a.section_code.localeCompare(b.section_code);
  return [...terms.values()]
    .sort((a, b) => b.year.localeCompare(a.year) || b.order - a.order)
    .map(({ key, classes }) => ({ key, classes: classes.sort(byCode) }));
}

export function classPath(item) {
  const parts = [item.academic_year, item.semester, item.section_code, item.subject_code];
  return `/section/${parts.map(encodeURIComponent).join("/")}`;
}
