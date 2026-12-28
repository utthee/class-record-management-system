import { FULL_NAME, STUDENT_NOTE } from "../../lib/app.js";
import { groupByCategory, percent } from "../../lib/assessments.js";
import { today } from "../../lib/dates.js";
import { scaleInWords } from "../../lib/gradingScale.js";
import { FINAL_GRADE, finalGrade, GRADE_SO_FAR, statusOf } from "../../lib/labels.js";
import { rateText } from "../attendance/attendance.js";

/** Flask puts the logo of the school here before it sends the email, or nothing. See src/school_logo/logo.py. */
const SCHOOL_LOGO = "<!--school-logo-->";
const CONTACT = "Questions about your grade? Contact your teacher.";
const NOT_SCORED = "Not scored yet";
const NOT_COUNTED = "Not counted";
const MOST_NAMES = 5; // what is missing is also in the table

const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);

/** What keeps the grade incomplete, in the order of the table, such as ["Quiz 2", "any counted work in Final exam", "attendance"]. */
const findMissing = ({ waiting }, groups) =>
  groups.flatMap(({ name, isAttendance, items }) => {
    if (waiting.includes(name)) return [isAttendance ? "attendance" : `any counted work in ${name}`];
    return items.filter(({ isMissing }) => isMissing).map(({ title }) => title);
  });

function inShort(names) {
  if (names.length <= MOST_NAMES) return names.join(", ");
  return `${names.slice(0, MOST_NAMES).join(", ")}, and ${names.length - MOST_NAMES} more`;
}

/** The scores as plain values: [{ name, weight, result, items: [{ title, value, isMissing, isCounted }] }]. */
function readScores({ student, assessments, categories }) {
  return groupByCategory({ categories, assessments }, { showsEmpty: true }).map(({ category, items }) => {
    const result = student.category_results[category.id];
    return {
      name: category.name,
      isAttendance: category.is_attendance,
      weight: `${percent(category.weight)} of grade`,
      result: category.is_attendance ? rateText(student.attendance) : result === null ? "No result yet" : `${result}%`,
      hasResult: category.is_attendance ? student.attendance.is_marked : result !== null,
      isEmpty: !category.is_attendance && items.length === 0,
      items: items.map((item) => ({
        title: item.title,
        value: student[item.title] === null ? NOT_SCORED : `${student[item.title]} / ${item.max_score}`,
        isMissing: student[item.title] === null && item.is_counted,
        isCounted: item.is_counted,
      })),
    };
  });
}

// Email apps need inline styles and tables. The classes are only for the dark colors
const SOFT = 'class="soft" style="color:#625b65;"';
const WARN = 'class="warn" style="color:#8a4b00;font-weight:bold;"';
const DARK = `
    :root { color-scheme: light dark; supported-color-schemes: light dark; }
    @media (max-width: 480px) { .side { padding-left: 18px !important; padding-right: 18px !important; } }
    @media (prefers-color-scheme: dark) {
      body, .page { background-color: #141216 !important; }
      .card, .card td, .card th, .card p { color: #f3f0f4 !important; }
      .card { background-color: #221f25 !important; }
      .box { background-color: #2e2a32 !important; }
      .line { border-color: #453f49 !important; }
      .card .soft, .soft { color: #c3bcc7 !important; }
      .card .warn { color: #ffc56e !important; }
      .card .name { color: #ffaaa6 !important; }
      .card .logo { background-color: #ffffff !important; padding: 4px !important; border-radius: 6px; }
      .card .banner, .card .banner h1, .card .banner p { color: #ffffff !important; }
    }`;

/**
 * The email for one student. `student` is a row of the grades, with a score or null per assessment title. While the grade is
 * incomplete, its percentage is only so far, and the final grade is INC. See describe in class_grades.py.
 */
export function gradeEmail({ student, assessments, categories, minimums, classInfo, courseName, teacher, sentOn = today() }) {
  const e = escapeHtml;
  const name = `${student.first_name} ${student.last_name}`;
  const { is_incomplete: isIncomplete, final_grade: grade, percentage } = student;
  const status = statusOf(student);
  const soFar = percentage === null ? "Nothing is scored yet" : `${student.grade_so_far} (${percentage}%)`;
  const className = `${classInfo.course_code} ${classInfo.section_code}, ${classInfo.semester}, A.Y. ${classInfo.academic_year}`;
  const groups = readScores({ student, assessments, categories });
  const missing = isIncomplete ? inShort(findMissing(student, groups)) : "";

  const fact = (label, value) => `<p style="margin:0;font-size:15px;"><span ${SOFT}>${label}</span><br><strong style="font-size:18px;">${e(value)}</strong></p>`;
  const cell = "padding:5px 0;border-bottom:1px solid #e2dfe3;font-size:15px;line-height:1.35;vertical-align:top;";
  const scoreRow = ({ title, value, isMissing, isCounted }) => `
          <tr>
            <td class="line" style="${cell}padding-right:12px;word-break:break-word;">${e(title)}${isCounted ? "" : ` <span ${SOFT}>(${NOT_COUNTED})</span>`}</td>
            <td class="line" align="right" style="${cell}white-space:nowrap;"><span ${isMissing ? WARN : isCounted ? "" : SOFT}>${e(value)}</span></td>
          </tr>`;
  const scores = groups.map((group) => `
          <tr>
            <th scope="colgroup" align="left" class="line" style="padding:14px 12px 5px 0;border-bottom:2px solid #8d868f;font-size:15px;line-height:1.35;"><span class="name" style="color:#a51d22;">${e(group.name)}</span> <span class="soft" style="color:#625b65;font-size:14px;font-weight:normal;white-space:nowrap;">${group.weight}</span></th>
            <th align="right" class="line" style="padding:14px 0 5px;border-bottom:2px solid #8d868f;font-size:15px;line-height:1.35;white-space:nowrap;vertical-align:bottom;"><span ${group.hasResult ? "" : WARN}>${e(group.result)}</span></th>
          </tr>${group.items.map(scoreRow).join("")}${group.isEmpty ? `
          <tr><td colspan="2" class="line" style="${cell}"><span ${SOFT}>No assessments yet</span></td></tr>` : ""}`);

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="light dark">
  <meta name="supported-color-schemes" content="light dark">
  <title>Your grades in ${e(classInfo.course_code)}</title>
  <style>${DARK}
  </style>
</head>
<body class="page" style="margin:0;padding:12px 8px 24px;background-color:#f4f3f5;color:#241f26;font-family:'Segoe UI',Roboto,Arial,sans-serif;font-size:16px;line-height:1.5;">
  <table role="presentation" class="card" align="center" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background-color:#ffffff;border-radius:16px;">
    <tr>
      <td class="side" style="padding:10px 28px;">
        <table role="presentation" cellspacing="0" cellpadding="0"><tr>${SCHOOL_LOGO}<td style="padding-left:8px;font-size:15px;font-weight:bold;">${e(FULL_NAME)}</td></tr></table>
      </td>
    </tr>
    <tr>
      <td class="banner side" style="padding:12px 28px 14px;background-color:#a51d22;color:#ffffff;">
        <h1 style="margin:0;font-size:21px;line-height:1.25;">${e(courseName)}</h1>
        <p style="margin:3px 0 0;font-size:14px;line-height:1.4;">${e(className)}</p>
      </td>
    </tr>
    <tr>
      <td class="side" style="padding:18px 28px 24px;">
        <p style="margin:0 0 12px;">Dear ${e(name)},</p>
        <table role="presentation" class="box" width="100%" cellspacing="0" cellpadding="0" style="background-color:#f4f3f5;border-radius:12px;">
          <tr>
            <td style="padding:12px 10px 14px 18px;vertical-align:top;white-space:nowrap;"><span ${SOFT}>${FINAL_GRADE}</span><br><strong style="font-size:46px;line-height:1.1;">${e(grade)}</strong></td>
            <td width="55%" style="padding:12px 14px 14px 10px;vertical-align:top;">${isIncomplete ? "" : `${fact("Percentage", `${percentage}%`)}<div style="height:6px;line-height:6px;font-size:6px;">&nbsp;</div>`}${fact("Status", status)}</td>
          </tr>${isIncomplete ? `
          <tr>
            <td colspan="2" class="line" style="padding:10px 18px 14px;border-top:1px solid #e2dfe3;font-size:15px;">
              <p style="margin:0;"><strong>${GRADE_SO_FAR}:</strong> ${e(soFar)}</p>${missing && `
              <p style="margin:4px 0 0;"><strong>Missing:</strong> <span ${WARN}>${e(missing)}</span></p>`}
              <p style="margin:4px 0 0;font-size:14px;"><span ${SOFT}>You have no ${finalGrade} until these are in. The grade so far can still change.</span></p>
            </td>
          </tr>` : ""}
        </table>
        <h2 style="margin:22px 0 0;font-size:18px;">Scores by category</h2>
        <table width="100%" cellspacing="0" cellpadding="0">${scores.join("")}
        </table>
        <p style="margin:12px 0 0;font-size:13px;line-height:1.45;"><span ${SOFT}>Grading scale. ${e(scaleInWords(minimums))}.</span></p>
        <p style="margin:22px 0 0;"><strong>${e(teacher)}</strong><br>Sent ${e(sentOn)}</p>
        <p style="margin:8px 0 0;">${CONTACT}</p>
      </td>
    </tr>
  </table>
  <p style="margin:14px 8px 0;text-align:center;font-size:13px;"><span ${SOFT}>${e(STUDENT_NOTE)}</span></p>
</body>
</html>`;

  const text = [
    `${courseName}\n${className}`,
    `Dear ${name},`,
    [
      `${FINAL_GRADE}: ${grade}`,
      ...(isIncomplete ? [] : [`Percentage: ${percentage}%`]),
      `Status: ${status}`,
      ...(isIncomplete ? [`${GRADE_SO_FAR}: ${soFar}`, ...(missing ? [`Missing: ${missing}`] : [])] : []),
    ].join("\n"),
    ...groups.map((group) => [
      `${group.name} (${group.weight}): ${group.result}`,
      ...group.items.map(({ title, value, isCounted }) => `- ${title}: ${value}${isCounted ? "" : ` (${NOT_COUNTED.toLowerCase()})`}`),
    ].join("\n")),
    `Grading scale. ${scaleInWords(minimums)}.`,
    `${teacher}\nSent ${sentOn}\n${CONTACT}`,
    STUDENT_NOTE,
  ].join("\n\n");

  return { to: student.email, subject: `Grades for ${classInfo.course_code} - ${classInfo.section_code}`, html, text };
}
