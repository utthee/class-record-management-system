import { Info, Target } from "lucide-react";
import { useMemo, useSyncExternalStore } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import LeaveGuard from "../../components/ui/LeaveGuard";
import SaveStatus from "../../components/ui/SaveStatus";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TabPage from "../../components/ui/TabPage";
import { classApi } from "../../lib/classes";
import { NEEDS_SETUP } from "../../lib/programOutcomes";
import SetupNotice from "../classes/SetupNotice";
import { useClass } from "../classes/useClass";
import { LinkBook } from "./linkBook";
import LinkGroup from "./LinkGroup";
import MissingPrograms from "./MissingPrograms";
import { useProgramOutcomes } from "./useProgramOutcomes";

/** A course of general education (GE): its own outcomes first, and program outcomes only as an extra. */
function GeneralEducation({ programs, ...group }) {
  const general = programs.filter(({ is_ge }) => is_ge);
  const others = programs.filter(({ is_ge }) => !is_ge);
  return (
    <>
      {general.length > 0 ? <LinkGroup {...group} programs={general} warns /> : (
        <div className="flex gap-3 rounded-2xl bg-ground px-4 py-3">
          <Info size={22} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p><strong className="font-semibold">General education has no outcomes yet.</strong> An admin adds them. Until then, there is nothing you have to link here.</p>
        </div>
      )}
      {others.length > 0 && (
        <section className="space-y-6 border-t border-line pt-8">
          <div>
            <h3 className="text-xl font-bold">Program outcomes (optional)</h3>
            <p className="mt-1 max-w-prose text-ink-soft">This course can also support the outcomes of a program. You can skip this part.</p>
          </div>
          <LinkGroup {...group} programs={others} as="h4" />
        </section>
      )}
    </>
  );
}

function Links({ book, data }) {
  const programs = useSyncExternalStore(book.subscribe, book.getPrograms);
  const group = { programs, learningOutcomes: data.learning_outcomes, setLink: book.setLink };
  return (
    <div className="mt-6 space-y-8">
      {data.is_ge ? <GeneralEducation {...group} /> : <LinkGroup {...group} warns />}
      <div className="space-y-2 text-ink-soft empty:hidden"><MissingPrograms data={data} /></div>
      <LeaveGuard book={book} nameOf={(code) => `LO${code}`} what="links" />
    </div>
  );
}

export default function OutcomesTab() {
  const { classInfo } = useClass();
  const { data, error, isLoading, reload } = useProgramOutcomes(classInfo);
  const book = useMemo(() => data && new LinkBook({
    programs: data.programs,
    save: (learningOutcome, outcome, isLinked) => api.put(classApi(classInfo, `learning_outcomes/${learningOutcome.id}/links/${outcome.id}`), { is_linked: isLinked }),
    onError: ({ learningOutcome, outcome, message }) => toast.error(`LO${learningOutcome.code} and ${outcome.code}: ${message}`),
  }), [classInfo, data]);

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <TabPage><Skeleton className="h-96" label="Loading outcomes" /></TabPage>;

  const hasOutcomes = data.learning_outcomes.length > 0;
  const hasLinks = hasOutcomes && data.programs.length > 0;
  const kind = data.is_ge ? "general education" : "program";
  return (
    <TabPage>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <h2 className="text-2xl leading-11 font-bold max-sm:leading-tight">Link to {kind} outcomes</h2>
        {hasLinks && <SaveStatus book={book} noun="link" />}
        <p className="basis-full text-ink-soft sm:-mt-2">
          <span className="block max-w-prose">Tick the {kind} outcomes that each learning outcome supports. Every tick is saved right away. Grades do not change.</span>
        </p>
      </div>
      {!hasOutcomes && <div className="mt-6"><SetupNotice item={classInfo} /></div>}
      {hasOutcomes && !hasLinks && (
        <EmptyState
          icon={Target}
          title={data.needs_setup ? "This course needs setup" : `No ${kind} outcomes yet`}
          text={data.needs_setup ? NEEDS_SETUP : data.is_ge ? "An admin adds the outcomes of general education. Until then, there is nothing you have to link here." : "An admin adds the outcomes. Then you can link them here."}
          as="h3"
        />
      )}
      {hasLinks && <Links book={book} data={data} />}
    </TabPage>
  );
}
