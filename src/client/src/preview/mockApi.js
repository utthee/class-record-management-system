import { CLASSES } from "./data";

/** Answers the same requests as Flask, in the same format, from made-up data. */
export const network = { isOffline: false };

const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });
const keyOf = (item) => [item.academic_year, item.semester, item.section_code, item.subject_code].join("|");

const routes = {
  "GET /api/section": () => ({
    subjects: CLASSES.map(({ academic_year, semester, section_code, subject_code, subject_name, students }) => ({
      academic_year, semester, section_code, subject_code, subject_name, student_count: students.length,
    })),
  }),
  "GET /api/section/details": ({ item }) => ({ subject_name: item.subject_name, learning_outcomes: item.learning_outcomes }),
  "GET /api/section/assessments": ({ item }) => ({
    assessments: item.assessments,
    learning_outcomes: item.learning_outcomes.map((description, index) => ({ code: index + 1, description })),
  }),
  "GET /api/students": ({ item }) => ({ students: item.students }),
  "GET /api/class_record": ({ item }) => {
    if (item.assessments.length === 0) return { class_records: null, assessments: null, columns: null };
    const records = item.students.map(({ student_id, first_name, last_name, email }) => ({
      student_id, first_name, last_name, email, ...item.scores[student_id],
    }));
    return {
      class_records: records.length > 0 ? records : null,
      assessments: Object.fromEntries(item.assessments.map(({ title, weight, max_score }) => [title, { weight, max_score }])),
      columns: [],
    };
  },
  "PUT /api/v2/class_record": ({ item, body }) => {
    item.scores[body.student_id][body.asmtId] = body.asmtScore ?? 0;
    return { message: "Data successfully saved!" };
  },
};

export async function mockTransport(url, { method, body }) {
  const { pathname, searchParams } = new URL(url, "http://preview");
  const isSave = method !== "GET";
  await new Promise((resolve) => setTimeout(resolve, isSave ? 600 : 250));
  if (isSave && network.isOffline) throw new TypeError("Failed to fetch");

  const values = isSave ? JSON.parse(body) : Object.fromEntries(searchParams);
  const item = CLASSES.find((candidate) => keyOf(candidate) === keyOf(values));
  if (!item && pathname !== "/api/section") return reply({ success: false, error: "Section not found." }, 404);
  return reply(routes[`${method} ${pathname}`]({ item, body: values }));
}
