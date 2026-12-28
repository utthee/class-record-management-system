import { Target, TrendingDown, TriangleAlert } from "lucide-react";
import { api } from "../../api/client";
import { AttentionLine } from "../../components/ui/AttentionList";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import { classApi, classUrl } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { linkedPrograms } from "../../lib/programOutcomes";
import { count } from "../../lib/count";
import { sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";
import { namedHighScoreItem } from "../grades/gradeAttention";
import { describeOutcomes, showPercent, studentResult } from "./learningOutcomes";
import OutcomeResult from "./OutcomeResult";
import OutcomeTarget, { ClassTarget } from "./OutcomeTarget";
import { useTargetDialogs } from "./useTargetDialogs";

/** A label under a result, so the meaning never depends on color alone. */
function Flag({ icon: Icon, className, children }) {
  return <span className={cn("flex items-center justify-end gap-1 text-sm font-semibold", className)}><Icon size={16} aria-hidden="true" />{children}</span>;
}

function StudentTable({ students, outcomes, highScores }) {
  const cell = "tabular border-b border-line px-4 py-3 text-right whitespace-nowrap";
  const name = "sticky left-0 z-[1] border-b border-r border-line px-4 py-3 text-left";
  return (
    <div tabIndex={0} role="region" aria-label="Results per student" className="mt-8 max-h-[calc(100dvh-9rem)] overflow-auto border-y border-line max-sm:-mx-(--edge) sm:rounded-2xl sm:border-x">
      <table className="w-full border-separate border-spacing-0">
        <caption className="sr-only">Average result of each student per learning outcome</caption>
        <thead>
          <tr>
            <th scope="col" className={cn(name, "sticky top-0 z-[2] bg-ground font-bold")}>Student</th>
            {outcomes.map(({ code, target }) => (
              <th key={code} scope="col" className={cn(cell, "sticky top-0 bg-ground font-bold")}>
                LO{code}
                <span className="block text-sm font-normal text-ink-soft">Target {target}%</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {students.map((student) => (
            <tr key={student.student_number}>
              <th scope="row" className={cn(name, "bg-sheet font-medium")}>{student.last_name}, {student.first_name}</th>
              {outcomes.map((outcome) => {
                const { result, isBelow, isAffected } = studentResult(student, outcome, highScores);
                return (
                  <td key={outcome.code} className={cn(cell, "align-top", result === null && "text-ink-soft", isAffected && "bg-warn-tint")}>
                    {result === null ? "No result" : showPercent(result)}
                    {isBelow && <Flag icon={TrendingDown} className="text-bad">Below target</Flag>}
                    {isAffected && <Flag icon={TriangleAlert} className="text-warn">Check score</Flag>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Results per learning outcome, from the scores saved on the server. */
export default function LearningOutcomesView({ classInfo, nameOf, onCorrect, onTargetsChanged }) {
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "outcomes"), async () => {
    const [results, { programs }] = await Promise.all([api.get(classApi(classInfo, "outcome_results")), api.get(classApi(classInfo, "outcomes"))]);
    return { ...results, data: sortStudents(results.data), programs };
  });
  const targets = useTargetDialogs({
    classInfo,
    classTarget: data?.class_target,
    outcomes: data?.learning_outcomes ?? [],
    onSaved: () => {
      reload();
      onTargetsChanged();
    },
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="pt-6"><Skeleton className="h-96" label="Loading results" /></div>;

  const outcomes = describeOutcomes(data);
  if (outcomes.length === 0) {
    return <EmptyState icon={Target} title="No learning outcomes yet" text="Add learning outcomes to this class to see results here." />;
  }

  const assessed = outcomes.filter(({ hasAssessment }) => hasAssessment);
  const own = outcomes.filter(({ is_own }) => is_own).length;
  return (
    <div className="pt-6">
      <div className="space-y-6">
        <AttentionLine items={[namedHighScoreItem(data.high_scores, nameOf, onCorrect)].filter(Boolean)} />
        <div>
          <ClassTarget target={data.class_target} onChange={targets.openClass} />
          <p className="mt-1 text-ink-soft">
            {own === 0 ? "Every learning outcome uses it." : `${count(own, "learning outcome has its", "learning outcomes have their")} own target.`} Targets do not change scores or grades.
          </p>
        </div>

        <ul className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
          {outcomes.map((outcome) => {
            const { code, description, result, hasAssessment, isAffected } = outcome;
            const without = data.data.length - (result?.students ?? 0);
            return (
              <OutcomeResult
                key={code}
                code={`LO${code}`}
                description={description}
                details={data.programs.length > 0 && <p className="text-ink-soft">{linkedPrograms(data.programs, code).join("; ") || "No outcome linked"}</p>}
                attainment={result?.attainment ?? null}
                average={result?.average}
                averageLabel="Class average"
              >
                <p>
                  {result && `${result.reached} of ${count(result.students, "student")} with a result reached ${outcome.target}%.`}
                  {result && without > 0 && ` ${count(without, "student")} without a result ${without === 1 ? "is" : "are"} left out.`}
                  {!result && (hasAssessment ? "Nothing is scored yet." : "No assessment is linked to it yet.")}
                </p>
                {isAffected && <p className="flex items-center gap-2 font-semibold text-warn"><TriangleAlert size={18} aria-hidden="true" className="shrink-0" />May be wrong, because a score is above the highest score.</p>}
                <div className="mt-2 text-ink"><OutcomeTarget outcome={outcome} onChange={() => targets.openOutcome(outcome)} /></div>
              </OutcomeResult>
            );
          })}
        </ul>
      </div>

      {assessed.length > 0 && <StudentTable students={data.data} outcomes={assessed} highScores={data.high_scores} />}
      <p className="pt-3 text-ink-soft">Work that is not scored yet is left out.</p>
      {targets.dialog}
    </div>
  );
}
