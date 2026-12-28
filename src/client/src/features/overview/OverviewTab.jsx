import { api } from "../../api/client";
import AttentionList from "../../components/ui/AttentionList";
import { ErrorState, Skeleton } from "../../components/ui/States";
import TabPage from "../../components/ui/TabPage";
import { classApi, classUrl } from "../../lib/classes";
import { useApi } from "../../lib/useApi";
import { useClass } from "../classes/useClass";
import CategoryList from "./CategoryList";
import GradeChart from "./GradeChart";
import OutcomeList from "./OutcomeList";
import { findAttention, isStarted, setupSteps } from "./overview";
import ResultSummary from "./ResultSummary";
import ScaleSection from "./ScaleSection";
import SetupSteps from "./SetupSteps";

/** How the class is doing and what needs attention. A new class shows how to start instead. */
export default function OverviewTab() {
  const { classInfo, details, reloadDetails } = useClass();
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo, "overview"), () => api.get(classApi(classInfo, "overview")));

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <TabPage><div className="space-y-6"><Skeleton className="h-28" label="Loading overview" /><Skeleton className="h-24" /><Skeleton className="h-72" /></div></TabPage>;

  const hasStarted = isStarted(data);
  const attention = findAttention(data, classInfo);
  const finishTargets = () => {
    reload();
    reloadDetails();
  };
  return (
    <TabPage>
      <div className="space-y-8">
        {(hasStarted || attention.length > 0) && <AttentionList items={attention} />}
        {hasStarted && <ResultSummary data={data} />}
        {/* On phones everything is below each other, in this order */}
        <div className="grid items-start gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div className="space-y-10">
            {hasStarted ? <GradeChart data={data} /> : <SetupSteps steps={setupSteps(data, classInfo)} />}
            <OutcomeList classInfo={classInfo} data={data} onSaved={finishTargets} />
          </div>
          <div className="space-y-10">
            <CategoryList classInfo={classInfo} categories={data.categories} />
            <ScaleSection classInfo={classInfo} scale={details.grading_scale} />
          </div>
        </div>
      </div>
    </TabPage>
  );
}
