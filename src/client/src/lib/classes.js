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
    a.course_code.localeCompare(b.course_code) || a.section_code.localeCompare(b.section_code);
  return [...terms.values()]
    .sort((a, b) => b.year.localeCompare(a.year) || b.order - a.order)
    .map(({ key, classes }) => ({ key, classes: classes.sort(byCode) }));
}

/** Address of a class page, such as /classes/123/grades. */
export const classUrl = ({ id }, tab = "grades") => `/classes/${id}/${tab}`;

/** Address of a class in Flask, such as /api/classes/123/scores. Flask checks that it is your class. */
export const classApi = ({ id }, path = "") => `/api/classes/${id}${path && `/${path}`}`;

/** What the browser typed or a link had, as an ID. Null if it can't be one. */
export const readId = (text) => (/^[1-9]\d{0,9}$/.test(text ?? "") ? Number(text) : null);

/** The values of an address from before classes had an ID, as Flask expects them. */
export const oldClassQuery = ({ year, semester, section, subject }) => ({ academic_year: year, semester, section_code: section, course_code: subject });

/** "1st Semester, A.Y. 2026–2027" */
export function termLabel({ academic_year, semester }) {
  return `${semester}, A.Y. ${academic_year.replace("-", "–")}`;
}
