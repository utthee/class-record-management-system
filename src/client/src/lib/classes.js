/** In order. The database stores their position, starting from 1. */
export const SEMESTERS = ["1st Semester", "2nd Semester", "Summer Term"];

const semesterNumber = (semester) => SEMESTERS.indexOf(semester) + 1;

/**
 * The school year starts in August: the 1st semester until December, the 2nd until May,
 * and the summer term in June and July.
 */
export function currentTerm(today = new Date()) {
  const [year, month] = [today.getFullYear(), today.getMonth() + 1];
  const start = month >= 8 ? year : year - 1;
  return { academic_year: `${start}-${start + 1}`, semester: SEMESTERS[month >= 8 ? 0 : month <= 5 ? 1 : 2] };
}

/** Group classes by school term, newest term first. */
export function groupClassesByTerm(classes) {
  const terms = new Map();
  for (const item of classes) {
    const key = `${item.academic_year} ${item.semester}`;
    if (!terms.has(key)) {
      terms.set(key, { key, year: item.academic_year, order: semesterNumber(item.semester), classes: [] });
    }
    terms.get(key).classes.push(item);
  }

  const byCode = (a, b) =>
    a.subject_code.localeCompare(b.subject_code) || a.section_code.localeCompare(b.section_code);
  return [...terms.values()]
    .sort((a, b) => b.year.localeCompare(a.year) || b.order - a.order)
    .map(({ key, classes }) => ({ key, classes: classes.sort(byCode) }));
}

/** Address of a class page. Together, the four parts identify one class. */
export function classUrl(item, tab = "grades") {
  const parts = [item.academic_year, semesterNumber(item.semester), item.section_code, item.subject_code];
  return `/classes/${parts.map(encodeURIComponent).join("/")}/${tab}`;
}

/** Only the four values that identify a class, as the API expects them. */
export const sectionOf = ({ academic_year, semester, section_code, subject_code }) => ({ academic_year, semester, section_code, subject_code });

/** Turn the address back into the values the API expects. */
export function classFromParams({ year, semester, section, subject }) {
  return {
    academic_year: year,
    semester: SEMESTERS[Number(semester) - 1] ?? semester,
    section_code: section,
    subject_code: subject,
  };
}

/** "1st Semester, A.Y. 2026–2027" */
export function termLabel({ academic_year, semester }) {
  return `${semester}, A.Y. ${academic_year.replace("-", "–")}`;
}
