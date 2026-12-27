import { Check, CircleCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../../api/client";
import BackLink from "../../../components/ui/BackLink";
import Button from "../../../components/ui/Button";
import ConfirmDialog from "../../../components/ui/ConfirmDialog";
import { EmptyState, ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import { programUrl } from "../programs/programs";
import SourceLink from "./SourceLink";

const Nameless = ({ codes }) => codes.length > 0 && (
  <p className="text-warn">{count(codes.length, "course has", "courses have")} no official name yet: {codes.join(", ")}. Choose the name in Courses.</p>
);

/** One line with what waits, and a button to approve it. */
function Group({ group, title, onApprove, children }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
      <div className="min-w-56 flex-1">
        {title}
        {group.text && <p className="text-ink-soft">{group.text}</p>}
        <Nameless codes={group.nameless} />
        {children}
      </div>
      {group.count > 0 && <Button icon={Check} aria-label={`Approve all of ${group.code ?? "the others"}`} onClick={onApprove}>Approve all</Button>}
    </div>
  );
}

/** Everything that was imported from the catalog and waits for an admin. */
export default function CatalogReviewPage() {
  const { data, error, isLoading, reload } = useApi("admin/catalog/review", () => api.get("/api/admin/catalog/review"));
  const [asking, setAsking] = useState(null); // { kind, group }

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={5} className="h-16" label="Loading what was imported" /></div>;

  const { colleges, other } = data;
  const programs = (list) => (
    <ul className="divide-y divide-line sm:pl-6">
      {list.map((program) => (
        <li key={program.id}>
          <Group
            group={program}
            onApprove={() => setAsking({ kind: "programs", group: program })}
            title={<h4 className="text-lg font-semibold break-words"><Link to={programUrl(program)} className="underline-offset-4 hover:underline">{program.code}, {program.name}</Link></h4>}
          >
            <SourceLink url={program.source} />
          </Group>
        </li>
      ))}
    </ul>
  );
  const isEmpty = colleges.length === 0 && other.count === 0 && other.nameless.length === 0;
  return (
    <>
      <BackLink to="/admin/programs">All programs</BackLink>
      <h2 className="mt-2 text-2xl font-bold">Imported, needs review</h2>
      <p className="mt-1 max-w-2xl text-ink-soft">Check these with the official source. Open a program or course to correct it. Approve all of a program includes its outcomes and courses, and approve all of a college includes its programs.</p>
      {isEmpty && <EmptyState icon={CircleCheck} title="Nothing to review" text="Everything that was imported is approved." as="h3" />}
      {colleges.map((college) => (
        <section key={college.id} className="mt-8">
          <div className="border-b-2 border-maroon">
            <Group group={college} onApprove={() => setAsking({ kind: "colleges", group: college })} title={<h3 className="text-xl font-bold break-words text-maroon">{college.code}, {college.name}</h3>}>
              <SourceLink url={college.source} />
            </Group>
          </div>
          {programs(college.programs)}
        </section>
      ))}
      {(other.count > 0 || other.nameless.length > 0) && (
        <section className="mt-8">
          <div className="border-b-2 border-maroon">
            <Group group={other} onApprove={() => setAsking({ kind: "other", group: other })} title={<h3 className="text-xl font-bold text-maroon">Without a college</h3>}>
              <p className="text-ink-soft">Courses that are not in a program or department yet. <Link to="/admin/courses?show=imported" className="font-semibold text-maroon underline underline-offset-4">Show imported courses</Link></p>
            </Group>
          </div>
          {programs(other.programs)}
        </section>
      )}

      {asking && (
        <ConfirmDialog
          title={asking.kind === "other" ? "Approve what has no college?" : `Approve all of ${asking.group.code}?`}
          description={`${asking.group.text}. This only means that you checked them. You can still correct each one later.`}
          confirmLabel="Approve all"
          workingLabel="Approving…"
          onConfirm={async () => {
            try {
              await api.post("/api/admin/catalog/approve", { kind: asking.kind, id: asking.group.id, count: asking.group.count });
            } catch (e) {
              if (e.status === 409) reload();
              throw e;
            }
            toast.success(`${count(asking.group.count, "item")} approved`);
            setAsking(null);
            reload();
          }}
          onClose={() => setAsking(null)}
        />
      )}
    </>
  );
}
