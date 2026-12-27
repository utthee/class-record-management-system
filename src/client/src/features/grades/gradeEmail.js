import { groupByCategory, percent, shareText } from "../../lib/assessments.js";
import { rangesOf, scaleInWords } from "../../lib/gradingScale.js";
import { FINAL_GRADE } from "../../lib/labels.js";

const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);

/** The same bands as before the redesign. */
function performance(percentage) {
  if (percentage >= 90) return "Excellent";
  if (percentage >= 80) return "Good Standing";
  if (percentage >= 75) return "Satisfactory";
  return "Needs Improvement";
}

/**
 * The email for one student. `student` has names, email, percentage, final_grade, is_incomplete
 * and a score per assessment title. The percentage and score can be null. Email apps need inline styles and tables.
 */
export function gradeEmail({ student, assessments, categories, minimums, classInfo, courseName, teacher }) {
  const e = escapeHtml;
  const name = `${student.first_name} ${student.last_name}`;
  const hasGrade = student.percentage !== null;
  const isIncomplete = student.is_incomplete;
  const status = isIncomplete ? "Incomplete" : performance(Number(student.percentage));
  const row = (label, value, isStrong) => `
          <tr>
            <td style="padding:10px 0;border-bottom:1px solid #e2dfe3;color:${isStrong ? "#241f26" : "#625b65"};">${label}</td>
            <td align="right" style="padding:10px 0;border-bottom:1px solid #e2dfe3;font-weight:bold;white-space:nowrap;">${value}</td>
          </tr>`;

  const share = (item) => (item.is_counted ? `${shareText(item)} of grade` : "Not counted in the grade");
  const scoreRow = (item) => row(
    `${e(item.title)}<br><span style="font-size:14px;">${share(item)}</span>`,
    student[item.title] === null ? "Not scored yet" : `${e(student[item.title])} out of ${e(item.max_score)}`,
  );
  const scores = groupByCategory({ categories, assessments }, { showsEmpty: true }).map(({ category, items }) => `
          <tr>
            <th colspan="2" align="left" style="padding:18px 0 4px;font-size:16px;color:#a51d22;">${e(category.name)}, ${percent(category.weight)} of grade</th>
          </tr>${items.length > 0 ? items.map(scoreRow).join("") : row("Nothing here yet", "")}`);

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Your grades in ${e(classInfo.course_code)}</title>
</head>
<body style="margin:0;padding:24px 12px;background-color:#f4f3f5;color:#241f26;font-family:'Segoe UI',Roboto,Arial,sans-serif;font-size:16px;line-height:1.5;">
  <table role="presentation" align="center" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background-color:#ffffff;border-radius:16px;">
    <tr>
      <td style="padding:28px 32px;background-color:#a51d22;border-radius:16px 16px 0 0;color:#ffffff;">
        <h1 style="margin:0;font-size:26px;line-height:1.25;">${e(courseName)}</h1>
        <p style="margin:6px 0 0;">${e(classInfo.course_code)}, section ${e(classInfo.section_code)}<br>${e(classInfo.semester)}, A.Y. ${e(classInfo.academic_year)}</p>
      </td>
    </tr>
    <tr>
      <td style="padding:28px 32px;">
        <p style="margin:0 0 20px;">Dear ${e(name)},</p>
        <p style="margin:0 0 20px;">Here are your grades for this class.</p>
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:28px;">${row("Percentage", hasGrade ? `${e(student.percentage)}%` : "No grade yet", true)}${row(FINAL_GRADE, hasGrade ? e(student.final_grade) : "No grade yet", true)}${row(isIncomplete ? "Status" : "Performance", status, true)}
        </table>
        <h2 style="margin:0 0 4px;font-size:19px;">Scores</h2>
        <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:12px;">${scores.join("")}
        </table>
        <h2 style="margin:28px 0 4px;font-size:19px;">Grading scale</h2>
        <table width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:24px;font-size:14px;">${rangesOf(minimums)
          .map(({ grade, text }) => `
          <tr>
            <td style="padding:4px 0;font-weight:bold;">${grade}</td>
            <td align="right" style="padding:4px 0;">${text}</td>
          </tr>`)
          .join("")}
        </table>
${isIncomplete ? `        <p style="margin:0 0 24px;color:#625b65;font-size:14px;">This grade is incomplete. Work that is not scored yet is left out, so the grade can still change.</p>\n` : ""}        <p style="margin:0;">If you have questions about your grades, please contact your instructor.</p>
        <p style="margin:20px 0 0;"><strong>${e(teacher)}</strong><br>Instructor</p>
      </td>
    </tr>
  </table>
  <p style="margin:16px 0 0;text-align:center;color:#625b65;font-size:13px;">Sent from the Class Record System.</p>
</body>
</html>`;

  return {
    to: student.email,
    subject: `Grades for ${classInfo.course_code} - ${classInfo.section_code}`,
    html,
    text: `Grades for ${name}: ${hasGrade ? `${student.percentage}% (${FINAL_GRADE}: ${student.final_grade})` : "No grade yet"}${isIncomplete ? " - Incomplete" : ""}\nGrading scale: ${scaleInWords(minimums)}`,
  };
}
