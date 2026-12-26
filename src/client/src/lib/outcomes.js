/**
 * Class results per learning outcome, from /api/achievements.
 * Flask leaves out missing scores, so a result is null if nothing is scored.
 * An average only counts students who have a result for that outcome, while the
 * attainment is measured against everyone enrolled.
 */
export function summarizeOutcomes(students, target) {
  const total = students[0]?.total_students ?? 0;
  const codes = [...new Set(students.flatMap(({ clo_info }) => clo_info.map((o) => o.learning_outcome_code)))].sort((a, b) => a - b);
  return codes.map((code) => {
    const results = students
      .map(({ clo_info }) => clo_info.find((o) => o.learning_outcome_code === code)?.average_normalized)
      .filter((result) => result !== undefined && result !== null);
    const reached = results.filter((result) => result >= target).length;
    return {
      code,
      average: results.length > 0 ? results.reduce((sum, result) => sum + result, 0) / results.length : null,
      reached,
      attainment: total > 0 ? (reached / total) * 100 : 0,
    };
  });
}
