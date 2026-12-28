import { api } from "../../api/client";
import { ErrorState, Skeleton } from "../../components/ui/States";
import TabPage from "../../components/ui/TabPage";
import { groupByType } from "../../lib/assessments";
import { classApi, classUrl, termLabel } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import CategorySection from "../assessments/CategorySection";
import ScaleSection from "../grades/gradingScale/ScaleSection";
import OutcomeTarget, { ClassTarget } from "../outcomes/OutcomeTarget";
import { useTargetDialogs } from "../outcomes/useTargetDialogs";
import SetupNotice from "./SetupNotice";
import { useClass } from "./useClass";

/** Rows of { label, count } as simple horizontal bars. */
function BarList({ title, rows }) {
  const max = Math.max(1, ...rows.map(({ count }) => count));
  return (
    <section>
      <h2 className="text-xl font-bold">{title}</h2>
      <dl className="mt-4 space-y-3">
        {rows.map(({ label, count }) => (
          <div key={label} className="grid grid-cols-[7.5rem_minmax(0,1fr)_1.5rem] items-center gap-3">
            <dt className="truncate">{label}</dt>
            <dd aria-hidden="true" className="h-4 rounded-full bg-ground">
              <div className="h-full rounded-full bg-(--cover)" style={{ width: `${(count / max) * 100}%` }} />
            </dd>
            <dd className="tabular text-right font-semibold">{count}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function OverviewTab() {
  const { classInfo, details, reloadDetails } = useClass();
  const classTarget = details.outcome_target;
  const outcomes = details.learning_outcomes.map(({ id, description, target }, index) => (
    { id, code: index + 1, description, target: target ?? classTarget, is_own: target !== null }
  ));
  const targets = useTargetDialogs({ classInfo, classTarget, outcomes, onSaved: reloadDetails });
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "overview"), () =>
    api.get(classApi(classInfo, "assessments")),
  );

  if (error) return <ErrorState message={error.message} onRetry={reload} />;

  const facts = [
    ["Course", details.course_name],
    ["Course code", classInfo.course_code],
    ["Section", classInfo.section_code],
    ["Term", termLabel(classInfo)],
  ];

  return (
    <TabPage>
      <div className="grid gap-x-16 gap-y-12 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <section>
          <h2 className="text-xl font-bold">Learning outcomes</h2>
          {details.learning_outcomes.length === 0 && <div className="mt-4"><SetupNotice item={classInfo} /></div>}
          <ul className="mt-2 divide-y divide-line">
            {outcomes.map((outcome) => (
              <li key={outcome.code} className="flex gap-4 py-4">
                <span className="grid h-8 w-12 shrink-0 place-items-center rounded-lg bg-(--cover) text-sm font-bold text-white">LO{outcome.code}</span>
                <div className="min-w-0 space-y-1">
                  <p className="max-w-prose pt-0.5 text-lg break-words">{outcome.description}</p>
                  <OutcomeTarget outcome={outcome} onChange={() => targets.openOutcome(outcome)} />
                </div>
              </li>
            ))}
          </ul>
          {outcomes.length > 0 && <div className="border-t border-line pt-4"><ClassTarget target={classTarget} onChange={targets.openClass} /></div>}
          {targets.dialog}
        </section>

        <div className="space-y-12">
          <section>
            <h2 className="text-xl font-bold">Class details</h2>
            <dl className="mt-4 space-y-3">
              {facts.map(([label, value]) => (
                <div key={label} className="grid grid-cols-[7.5rem_minmax(0,1fr)] gap-3">
                  <dt className="text-ink-soft">{label}</dt>
                  <dd className="font-medium">{value}</dd>
                </div>
              ))}
            </dl>
          </section>
          <ScaleSection classInfo={classInfo} scale={details.grading_scale} />
          {data && <CategorySection classInfo={classInfo} categories={data.categories} />}
          {isLoading ? (
            <Skeleton count={2} className="h-44" label="Loading assessments" />
          ) : (
            data.assessments.length > 0 && (
              <>
                {data.learning_outcomes.length > 0 && (
                  <BarList
                    title="Assessments per learning outcome"
                    rows={data.learning_outcomes.map(({ id, code }) => ({
                      label: `LO${code}`,
                      count: data.assessments.filter(({ is_counted, learning_outcome_ids }) => is_counted && learning_outcome_ids?.includes(id)).length,
                    }))}
                  />
                )}
                <BarList
                  title="Assessments by type"
                  rows={groupByType(data.assessments).map(({ plural, items }) => ({ label: plural, count: items.length }))}
                />
              </>
            )
          )}
        </div>
      </div>
    </TabPage>
  );
}
