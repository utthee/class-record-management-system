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

const SEMESTER_NAMES = Object.keys(SEMESTER_ORDER);

/** Address of a class page. Together, the four parts identify one class. */
export function classUrl(item, tab = "grades") {
  const parts = [item.academic_year, SEMESTER_ORDER[item.semester], item.section_code, item.subject_code];
  return `/classes/${parts.map(encodeURIComponent).join("/")}/${tab}`;
}

/** Turn the address back into the values the API expects. */
export function classFromParams({ year, semester, section, subject }) {
  return {
    academic_year: year,
    semester: SEMESTER_NAMES[Number(semester) - 1] ?? semester,
    section_code: section,
    subject_code: subject,
  };
}

/** "1st Semester, A.Y. 2026–2027" */
export function termLabel({ academic_year, semester }) {
  return `${semester}, A.Y. ${academic_year.replace("-", "–")}`;
}
