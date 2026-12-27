import { ChevronRight, FileUp, GraduationCap, Plus } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../../api/client";
import Badge from "../../../components/ui/Badge";
import Button from "../../../components/ui/Button";
import Notice from "../../../components/ui/Notice";
import { EmptyState, ErrorState, Skeleton } from "../../../components/ui/States";
import { count } from "../../../lib/count";
import { useApi } from "../../../lib/useApi";
import { programUrl } from "./programs";

const heading = "border-b-2 border-maroon pb-2 text-2xl font-bold text-maroon";

export default function ProgramsTab() {
  const navigate = useNavigate();
  const { data: loaded, error, isLoading, reload } = useApi("admin/programs", async () => {
    const [{ programs }, review] = await Promise.all([api.get("/api/admin/programs"), api.get("/api/admin/catalog/review")]);
    return { programs, waiting: review.count };
  });

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <div className="space-y-3"><Skeleton count={5} className="h-14" label="Loading programs" /></div>;

  const { programs: data, waiting } = loaded;
  // Without students, a program that has a name can wait in the normal list
  const isUrgent = ({ needs_setup, name, student_count }) => needs_setup && (name === null || student_count > 0);
  const needSetup = data.filter(isUrgent);
  const ready = data.filter((program) => !isUrgent(program));
  return (
    <>
      {waiting > 0 && (
        <div className="mb-8">
          <Notice title={`${count(waiting, "imported item needs", "imported items need")} a review.`} action={<Button onClick={() => navigate("/admin/programs/review")}>Review</Button>}>
            You can approve everything of a college or a program at once.
          </Notice>
        </div>
      )}
      {needSetup.length > 0 && (
        <section className="mb-10">
          <h2 className={heading}>Needs setup <span className="text-lg font-semibold text-ink-soft">{needSetup.length}</span></h2>
          <p className="mt-3 max-w-2xl text-ink-soft">Students use these programs, but they have no active outcome yet. Their classes, scores and grades keep working.</p>
          <ul className="mt-1 divide-y divide-line">
            {needSetup.map(({ id, code, name, student_count }) => (
              <li key={id} className="flex items-center gap-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="text-lg font-semibold break-words">{code}{name && `, ${name}`}</p>
                  <p className="text-ink-soft">{count(student_count, "student")}</p>
                </div>
                <Button icon={Plus} aria-label={`Add outcomes to ${code}`} onClick={() => navigate(programUrl({ id }, name === null ? "/setup" : ""))}>Add outcomes</Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mb-10">
        <h2 className={heading}>General education</h2>
        <Link to="/admin/programs/general-education" className="mt-2 flex items-center gap-4 rounded-xl py-3 hover:bg-ground sm:px-2">
          <span className="min-w-0 flex-1">
            <span className="block text-lg font-semibold">General education (GE)</span>
            <span className="block text-ink-soft">Its own outcomes, for the students of every program</span>
          </span>
          <ChevronRight size={22} aria-hidden="true" className="shrink-0 text-ink-soft" />
        </Link>
      </section>

      <section>
        <h2 className={heading}>Programs <span className="text-lg font-semibold text-ink-soft">{ready.length}</span></h2>
        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="max-w-xl text-ink-soft">Open a program to change its outcomes or see its results.</p>
          <div className="flex shrink-0 flex-wrap gap-3">
            <Button icon={FileUp} onClick={() => navigate("/admin/programs/import")}>Import catalog</Button>
            <Button variant="primary" icon={Plus} onClick={() => navigate("/admin/programs/new")}>Add program</Button>
          </div>
        </div>
        {ready.length === 0 && <EmptyState icon={GraduationCap} title="No programs yet" text="Add a program together with its first outcome." as="h3" />}
        <ul className="mt-3 divide-y divide-line">
          {ready.map(({ id, code, name, outcomes, student_count, needs_review }) => (
            <li key={id}>
              <Link to={programUrl({ id })} className="flex items-center gap-4 rounded-xl py-3 hover:bg-ground sm:px-2">
                <span className="min-w-0 flex-1">
                  <span className="block text-lg font-semibold break-words">{code}, {name}</span>
                  <span className="block text-ink-soft">{count(outcomes.filter(({ is_active }) => is_active).length, "active outcome")}, {count(student_count, "student")}</span>
                </span>
                {needs_review && <Badge tone="bg-warn-tint text-warn">Needs review</Badge>}
                <ChevronRight size={22} aria-hidden="true" className="shrink-0 text-ink-soft" />
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
