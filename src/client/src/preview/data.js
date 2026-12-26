/** Made-up classes, students and scores. Nobody here is real. */
const CURRENT = { academic_year: "2026-2027", semester: "1st Semester" };
const LAST = { academic_year: "2025-2026", semester: "2nd Semester" };

const FIRST = ["Alma", "Benjie", "Carla", "Dante", "Elisa", "Farid", "Grace", "Hassan", "Irene", "Jomar", "Kaye", "Lito", "Mina", "Nashreen", "Omar", "Paula", "Queenie", "Rico", "Samira", "Tomas", "Ursula", "Vince", "Warda", "Xander", "Yasmin", "Zandro"];
const LAST_NAMES = ["Abellana", "Bantuas", "Cabrera", "Dimaporo", "Echavez", "Flores", "Gandamra", "Hernaez", "Ibrahim", "Jumawan", "Kintanar", "Lucman", "Macaraya", "Neri", "Obach", "Pacasum", "Quijano", "Ramos", "Sarip", "Tawantawan", "Uy", "Villarin", "Wahab", "Ybañez", "Zosa", "Alonto"];

const STUDENTS = FIRST.map((first_name, i) => {
  const last_name = LAST_NAMES[(i * 7) % LAST_NAMES.length];
  return {
    student_id: `2099-${String(1000 + i * 37)}`,
    first_name,
    last_name,
    year_level: 1 + (i % 4),
    program_code: ["BSCS", "BSIT", "BSCA", "BSIS"][i % 4],
    email: `${first_name}.${last_name}@example.com`.toLowerCase().replace("ñ", "n"),
  };
});

const makeAssessment = (title, type, max_score, weight, date_taken, description, outcome) => ({
  title, type, max_score, weight, date_taken, description, benchmark: 0.6, linked_outcomes: [outcome],
});

const PROGRAMMING = [
  makeAssessment("Midterm Exam", "Exam", 100, 0.25, "2026-10-14", "Variables, conditions, and loops", 1),
  makeAssessment("Final Exam", "Exam", 100, 0.3, "2026-12-16", "Everything from the semester", 3),
  makeAssessment("Long Quiz 1", "Long Quiz", 50, 0.1, "2026-09-22", "Data types and operators", 1),
  makeAssessment("Long Quiz 2", "Long Quiz", 50, 0.1, "2026-11-18", "Functions and arrays", 2),
  makeAssessment("Loops Worksheet", "Assignment", 20, 0.05, "2026-09-30", "Ten practice problems", 1),
  makeAssessment("Grade Calculator", "Project", 60, 0.2, "2026-12-04", "A working console program, by pairs", 3),
];

export const CLASSES = [
  {
    ...CURRENT, subject_code: "CCC101", section_code: "CS1A", subject_name: "Computer Programming 1",
    learning_outcomes: [
      "Write programs that use variables, conditions, and loops",
      "Break a problem into functions and use arrays to store data",
      "Build and test a complete program that solves a real problem",
    ],
    students: STUDENTS, assessments: PROGRAMMING,
  },
  {
    ...CURRENT, subject_code: "CCC181", section_code: "CS3", subject_name: "Application Development and Emerging Technologies",
    learning_outcomes: ["Plan and build a web application", "Work with a database through an API"],
    students: STUDENTS.slice(3, 21),
    // These weights total 80% on purpose, to show the notice
    assessments: [
      makeAssessment("Project Proposal", "Presentation", 40, 0.2, "2026-09-10", "Ten-minute pitch", 1),
      makeAssessment("Database Design", "Assignment", 30, 0.2, "2026-10-08", "Diagram with explanations", 2),
      makeAssessment("Working Prototype", "Project", 100, 0.4, "2026-12-10", "Deployed and tested", 1),
    ],
  },
  {
    ...CURRENT, subject_code: "STT041", section_code: "B2", subject_name: "Descriptive Statistics",
    learning_outcomes: ["Summarize data with tables and charts"], students: STUDENTS.slice(0, 24), assessments: [],
  },
  {
    ...CURRENT, subject_code: "CSC124", section_code: "CS2B", subject_name: "Design and Analysis of Algorithms",
    learning_outcomes: ["Compare algorithms by running time"], students: STUDENTS.slice(8, 25), assessments: [],
  },
  {
    ...CURRENT, subject_code: "GEC109", section_code: "H4", subject_name: "Life and Works of Rizal",
    learning_outcomes: ["Discuss the works in their time"], students: [], assessments: [],
  },
  {
    ...LAST, subject_code: "CCC102", section_code: "CS1A", subject_name: "Computer Programming 2",
    learning_outcomes: ["Use classes and objects"], students: STUDENTS.slice(2, 24), assessments: [],
  },
  {
    ...LAST, subject_code: "CSC145", section_code: "CS2A", subject_name: "Computer Networks",
    learning_outcomes: ["Explain how networks move data"], students: STUDENTS.slice(5, 24), assessments: [],
  },
].map((item) => {
  const scores = {};
  item.students.forEach((student, s) => {
    scores[student.student_id] = Object.fromEntries(
      item.assessments.map(({ title, max_score }, a) => {
        // The final exam and project are not scored yet for some students
        const isUnscored = (title === "Final Exam" && s % 5 === 3) || (title === "Grade Calculator" && s % 9 === 4);
        const share = 0.58 + (((s * 31 + a * 17) % 40) / 100);
        return [title, isUnscored ? 0 : Math.round(share * max_score * 2) / 2];
      }),
    );
  });
  return { ...item, scores };
});
